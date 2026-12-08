"""Login gateway: typed XML policy → verChk → rndK → Argon2id auth + confirm mint."""

from __future__ import annotations

import asyncio
import secrets

from timesio.auth.service import AuthService
from timesio.auth.worlds import WorldDirectory
from timesio.domain.presence import PresenceService
from timesio.domain.registry import RedisWorldRegistry
from timesio.enums import LoginArena, PacketKind, XmlAction
from timesio.errors import AuthError, BanActiveError, ProtocolError, ProtocolFault
from timesio.gateway.base import Gateway
from timesio.gateway.connection import Connection
from timesio.infra.config import Settings
from timesio.infra.postgres import AsyncPostgres, PostgresPort
from timesio.infra.rate_limit import build_rate_limiter, default_login_policy
from timesio.infra.redis import RedisPort, create_redis
from timesio.protocol.codec import DecodedPacket
from timesio.protocol.xml_messages import (
    ApiKoResponse,
    ApiOkResponse,
    LoginRequest,
    PolicyResponse,
    RndKResponse,
    VerChkRequest,
)


def _is_xml_action(packet: DecodedPacket, action: XmlAction) -> bool:
    if packet.action == action.value:
        return True
    return packet.kind is PacketKind.XML and action.value in packet.raw


class LoginGateway(Gateway):
    """Typed login handshake with Argon2id verify + Redis confirm mint."""

    def __init__(
        self,
        settings: Settings,
        *,
        auth: AuthService | None = None,
        presence: PresenceService | None = None,
        redis: RedisPort | None = None,
        postgres: PostgresPort | None = None,
    ) -> None:
        super().__init__(settings)
        self._owns_redis = False
        self._owns_postgres = False
        self.redis = redis
        self.postgres = postgres

        if auth is not None:
            self.auth = auth
            return

        if self.redis is None:
            self.redis = create_redis(settings.validated_redis_url())  # type: ignore[assignment]
            self._owns_redis = True
        if presence is None:
            presence = PresenceService(
                redis=self.redis,  # type: ignore[arg-type]
                world_id=settings.world_id,
                confirm_ttl_seconds=settings.confirm_ttl_seconds,
            )
        if self.postgres is None:
            self.postgres = AsyncPostgres(settings.validated_postgres_dsn())
            self._owns_postgres = True

        from timesio.auth.repository import PostgresAuthRepository

        registry = RedisWorldRegistry(
            redis=self.redis,  # type: ignore[arg-type]
            ttl_seconds=settings.world_registry_ttl_seconds,
        )
        worlds = WorldDirectory.from_postgres(
            self.postgres,
            settings,
            presence=presence,
            registry=registry,
        )
        arenas: set[LoginArena] = set()
        for raw in settings.allowed_login_arenas():
            try:
                arenas.add(LoginArena(raw))
            except ValueError:
                continue
        login_limiter = build_rate_limiter(
            default_login_policy(
                limit=settings.login_rate_limit_max,
                window_seconds=settings.login_rate_limit_window_seconds,
                algorithm=settings.login_rate_limit_algorithm,
                fail_policy=settings.login_rate_limit_fail_policy,
            ),
            redis=self.redis,
        )
        self.auth = AuthService(
            repo=PostgresAuthRepository(self.postgres),
            presence=presence,
            worlds=worlds,
            client_mode=settings.client_mode,
            allowed_arenas=frozenset(arenas) or frozenset({LoginArena.W1}),
            rate_limiter=login_limiter,
        )

    @property
    def host(self) -> str:
        return self.settings.login_host

    @property
    def port(self) -> int:
        return self.settings.login_port

    async def close(self) -> None:
        if self._owns_postgres and isinstance(self.postgres, AsyncPostgres):
            await self.postgres.dispose()
        if self._owns_redis and self.redis is not None:
            await self.redis.aclose()

    async def on_connection(
        self,
        reader: asyncio.StreamReader,
        writer: asyncio.StreamWriter,
    ) -> None:
        connection = self.open_connection(reader, writer)
        rndk = secrets.token_hex(8)
        try:
            await connection.start()
            async with asyncio.timeout(self.settings.idle_timeout_seconds):
                await self._handshake(connection, rndk)
        except TimeoutError:
            return
        except ProtocolError as exc:
            await connection.disconnect(exc.fault)
            return
        finally:
            if not connection.closed:
                await connection.disconnect()

    async def _handshake(self, connection: Connection, rndk: str) -> None:
        first = await self.read_validated(connection)
        if first is None:
            return

        if first.kind is PacketKind.POLICY or first.raw.strip() == "":
            await connection.send(PolicyResponse(port=self.port))
            if first.kind is PacketKind.POLICY:
                first = await self.read_validated(connection)
                if first is None:
                    return

        if _is_xml_action(first, XmlAction.VER_CHK):
            try:
                ver = VerChkRequest.from_packet(first)
            except ValueError as exc:
                raise ProtocolError(ProtocolFault.MALFORMED_XML, str(exc)) from exc
            if ver.version == int(self.settings.api_version):
                await connection.send(ApiOkResponse())
            else:
                await connection.send(ApiKoResponse())
                return
        else:
            await connection.send(PolicyResponse(port=self.port))

        while True:
            async with asyncio.timeout(self.settings.idle_timeout_seconds):
                line = await connection.framer.read()
            if line is None:
                return
            pkt = self.decode_and_validate(line)

            if pkt.kind is PacketKind.POLICY:
                await connection.send(PolicyResponse(port=self.port))
                continue

            if _is_xml_action(pkt, XmlAction.RND_K):
                await connection.send(RndKResponse(key=rndk))
                continue

            if _is_xml_action(pkt, XmlAction.LOGIN):
                try:
                    request = LoginRequest.from_packet(pkt)
                except ValueError as exc:
                    raise ProtocolError(ProtocolFault.MALFORMED_XML, str(exc)) from exc
                await self._handle_login(connection, request)
                return

    async def _handle_login(self, connection: Connection, request: LoginRequest) -> None:
        try:
            success = await self.auth.authenticate(
                nick=request.nick,
                password=request.pword,
                arena=request.z,
            )
            packet = await self.auth.complete_login(success)
        except AuthError as exc:
            await connection.send(exc.wire.as_packet())
            return
        except BanActiveError as exc:
            await connection.send(exc.wire.as_packet())
            return
        await connection.send(packet)


async def handle_login_connection(
    reader: asyncio.StreamReader,
    writer: asyncio.StreamWriter,
    settings: Settings,
    *,
    auth: AuthService | None = None,
) -> None:
    gateway = LoginGateway(settings, auth=auth)
    try:
        await gateway.on_connection(reader, writer)
    finally:
        await gateway.close()


async def serve_login(settings: Settings) -> None:
    gateway = LoginGateway(settings)
    try:
        await gateway.serve()
    finally:
        await gateway.close()
