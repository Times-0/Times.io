"""World gateway: shared Gateway base + typed PacketRouter into WorldEngine."""

from __future__ import annotations

import asyncio
import contextlib
import uuid

from timesio.auth.player_load import PlayerLoader
from timesio.auth.repository import PostgresAuthRepository
from timesio.content import ContentCatalogService, PostgresCatalogRepository
from timesio.domain.chat_factory import build_chat_service
from timesio.domain.presence import PresenceService
from timesio.domain.registry import RedisWorldRegistry, WorldRegistry
from timesio.domain.session import Session
from timesio.domain.world import WorldEngine
from timesio.enums import PacketKind, SyncMode, XmlAction
from timesio.errors import (
    BackpressureError,
    FeatureNotAvailable,
    ProtocolError,
    WireError,
)
from timesio.gateway.base import Gateway
from timesio.infra.config import Settings
from timesio.infra.postgres import AsyncPostgres, PostgresPort
from timesio.infra.redis import RedisPort, create_redis
from timesio.protocol.handlers import build_world_router
from timesio.protocol.router import HandlerDeps, PacketRouter
from timesio.protocol.xml_messages import PolicyResponse
from timesio.sync import SyncDispatcher


class WorldGateway(Gateway):
    """World TCP gateway with XT validation, phase whitelist, and presence."""

    def __init__(
        self,
        settings: Settings,
        *,
        engine: WorldEngine | None = None,
        router: PacketRouter | None = None,
        redis: RedisPort | None = None,
        postgres: PostgresPort | None = None,
        player_loader: PlayerLoader | None = None,
        presence: PresenceService | None = None,
        registry: WorldRegistry | None = None,
        catalogs: ContentCatalogService | None = None,
        sync: SyncDispatcher | None = None,
    ) -> None:
        super().__init__(settings)
        self.redis = redis
        self.postgres = postgres
        self._owns_redis = False
        self._owns_postgres = False
        self.presence = presence
        self.registry = registry
        self.player_loader = player_loader
        self.catalogs = catalogs
        self.sync = sync or SyncDispatcher(mode=SyncMode(settings.sync_mode))

        production = engine is None and player_loader is None and presence is None
        if production:
            if self.redis is None:
                self.redis = create_redis(settings.validated_redis_url())  # type: ignore[assignment]
                self._owns_redis = True
            if self.postgres is None:
                self.postgres = AsyncPostgres(settings.validated_postgres_dsn())
                self._owns_postgres = True
            self.presence = PresenceService(
                redis=self.redis,  # type: ignore[arg-type]
                world_id=settings.world_id,
                confirm_ttl_seconds=settings.confirm_ttl_seconds,
            )
            if self.registry is None:
                self.registry = RedisWorldRegistry(
                    redis=self.redis,  # type: ignore[arg-type]
                    ttl_seconds=settings.world_registry_ttl_seconds,
                )
            self.player_loader = PlayerLoader(repo=PostgresAuthRepository(self.postgres))
            self.engine = WorldEngine(
                world_id=settings.world_id,
                capacity=settings.world_capacity,
                default_room_ext_id=settings.default_room_ext_id,
                presence=self.presence,
                registry=self.registry,
                sync=self.sync,
                plugin_config=settings.resolved_plugin_config(),
            )
            if self.catalogs is None:
                self.catalogs = ContentCatalogService(
                    repository=PostgresCatalogRepository(self.postgres),
                    sync=self.sync,
                )
                self.catalogs.bind_sync(self.sync)
            self.catalogs.bind_world(self.engine)
            self._maybe_attach_postgres_listen(settings)
        else:
            if self.presence is None and self.redis is not None:
                self.presence = PresenceService(
                    redis=self.redis,
                    world_id=settings.world_id,
                    confirm_ttl_seconds=settings.confirm_ttl_seconds,
                )
            if self.registry is None and self.redis is not None:
                self.registry = RedisWorldRegistry(
                    redis=self.redis,
                    ttl_seconds=settings.world_registry_ttl_seconds,
                )
            if self.player_loader is None and self.postgres is not None:
                self.player_loader = PlayerLoader(repo=PostgresAuthRepository(self.postgres))
            if engine is not None:
                self.engine = engine
            else:
                self.engine = WorldEngine(
                    world_id=settings.world_id,
                    capacity=settings.world_capacity,
                    default_room_ext_id=settings.default_room_ext_id,
                    presence=self.presence,
                    registry=self.registry,
                    plugin_config=settings.resolved_plugin_config(),
                )
            if self.presence is None:
                self.presence = self.engine.presence
            if self.registry is None:
                self.registry = self.engine.registry
            elif self.engine.registry is None:
                self.engine.registry = self.registry
            if self.catalogs is None and self.postgres is not None:
                self.catalogs = ContentCatalogService(
                    repository=PostgresCatalogRepository(self.postgres),
                    sync=self.sync,
                )
                self.catalogs.bind_sync(self.sync)
            if self.catalogs is not None:
                self.catalogs.bind_world(self.engine)
            if sync is None and isinstance(self.postgres, AsyncPostgres):
                self._maybe_attach_postgres_listen(settings)

        self.engine.chat = build_chat_service(
            settings,
            self.engine.rooms,
            redis=self.redis,
        )
        self.router = router or build_world_router()

    def _maybe_attach_postgres_listen(self, settings: Settings) -> None:
        """Wire asyncpg LISTEN/NOTIFY when SYNC_MODE uses db_listen and DSN is known."""
        if not self.sync.uses_db_listen:
            return
        if self.sync.listen_bridge is not None:
            return
        self.sync.attach_postgres_dsn(settings.validated_postgres_dsn())

    async def register_in_registry(self) -> None:
        """Advertise this world process in the Redis host:port registry."""
        if self.registry is None:
            return
        await self.registry.register(
            self.settings.world_id,
            self.settings.world_advertise_host,
            self.settings.world_port,
            name=self.settings.world_name,
            capacity=self.settings.world_capacity,
        )

    async def deregister_from_registry(self) -> None:
        if self.registry is None:
            return
        await self.registry.deregister(self.settings.world_id)

    async def _registry_heartbeat_loop(self) -> None:
        interval = self.settings.world_registry_heartbeat_seconds
        while True:
            await asyncio.sleep(interval)
            if self.registry is None:
                return
            await self.registry.refresh_population(self.settings.world_id)

    async def hydrate_catalogs(self) -> None:
        """Load Postgres place catalogs into the room engine when rows exist."""
        await self.sync.start()
        if self.catalogs is None:
            return
        self.catalogs.bind_world(self.engine)
        await self.catalogs.hydrate_world(self.engine, replace=True)

    @property
    def host(self) -> str:
        return self.settings.world_host

    @property
    def port(self) -> int:
        return self.settings.world_port

    def handler_deps(self, session: Session) -> HandlerDeps:
        deps = HandlerDeps().bind(session, self.engine)
        if self.player_loader is not None:
            deps.bind(self.player_loader)
        if self.presence is not None:
            deps.bind(self.presence)
        return deps

    async def close(self) -> None:
        await self.sync.stop()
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
        session = Session(
            session_id=str(uuid.uuid4()),
            send=connection.as_send_fn(),
            connection=connection,
        )
        deps = self.handler_deps(session)

        try:
            await connection.start()
            if self.engine.is_full():
                await connection.write_direct(WireError.WORLD_FULL.as_packet())
                return

            async with asyncio.timeout(self.settings.idle_timeout_seconds):
                async for line in connection.framer.lines():
                    async with asyncio.timeout(self.settings.idle_timeout_seconds):
                        try:
                            packet = self.decode_and_validate(line)
                        except ProtocolError as exc:
                            await connection.disconnect(exc.fault)
                            return

                        if packet.kind is PacketKind.POLICY:
                            await connection.send(PolicyResponse(port=self.port))
                            continue

                        if packet.action == XmlAction.VER_CHK.value or (
                            packet.kind is PacketKind.XML and XmlAction.VER_CHK.value in packet.raw
                        ):
                            continue

                        try:
                            await self.router.dispatch(
                                session.phase,
                                packet,
                                deps,
                                session=session,
                            )
                        except FeatureNotAvailable:
                            # Capability mismatch: consume without feature handlers.
                            continue
                        except BackpressureError:
                            await connection.disconnect()
                            return
        except TimeoutError:
            return
        finally:
            await self.engine.disconnect(session)
            if not connection.closed:
                await connection.disconnect()


async def handle_world_connection(
    reader: asyncio.StreamReader,
    writer: asyncio.StreamWriter,
    settings: Settings,
    engine: WorldEngine,
    router: PacketRouter | None = None,
    *,
    player_loader: PlayerLoader | None = None,
    presence: PresenceService | None = None,
) -> None:
    gateway = WorldGateway(
        settings,
        engine=engine,
        router=router,
        player_loader=player_loader,
        presence=presence,
    )
    try:
        await gateway.on_connection(reader, writer)
    finally:
        await gateway.close()


async def serve_world(
    settings: Settings,
    *,
    redis: RedisPort | None = None,
    postgres: PostgresPort | None = None,
) -> None:
    gateway = WorldGateway(settings, redis=redis, postgres=postgres)
    heartbeat: asyncio.Task[None] | None = None
    try:
        await gateway.hydrate_catalogs()
        await gateway.register_in_registry()
        heartbeat = asyncio.create_task(
            gateway._registry_heartbeat_loop(),
            name=f"timesio:world-registry:{settings.world_id}",
        )
        await gateway.serve()
    finally:
        if heartbeat is not None:
            heartbeat.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await heartbeat
        await gateway.deregister_from_registry()
        await gateway.close()
