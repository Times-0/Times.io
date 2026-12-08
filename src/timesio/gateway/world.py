"""World gateway: shared Gateway base + typed PacketRouter into WorldEngine."""

from __future__ import annotations

import asyncio
import uuid

from timesio.domain.presence import PresenceService
from timesio.domain.session import Session
from timesio.domain.world import WorldEngine
from timesio.enums import PacketKind, XmlAction
from timesio.errors import (
    BackpressureError,
    FeatureNotAvailable,
    ProtocolError,
    WireError,
)
from timesio.gateway.base import Gateway
from timesio.infra.config import Settings
from timesio.infra.redis import RedisPort, create_redis
from timesio.protocol.handlers import build_world_router
from timesio.protocol.router import HandlerDeps, PacketRouter
from timesio.protocol.xml_messages import PolicyResponse


class WorldGateway(Gateway):
    """World TCP gateway with XT validation, phase whitelist, and presence."""

    def __init__(
        self,
        settings: Settings,
        *,
        engine: WorldEngine | None = None,
        router: PacketRouter | None = None,
        redis: RedisPort | None = None,
    ) -> None:
        super().__init__(settings)
        self.redis = redis
        if engine is not None:
            self.engine = engine
        else:
            presence = None
            if redis is not None:
                presence = PresenceService(redis=redis, world_id=settings.world_id)
            self.engine = WorldEngine(
                world_id=settings.world_id,
                capacity=settings.world_capacity,
                default_room_ext_id=settings.default_room_ext_id,
                presence=presence,
            )
        self.router = router or build_world_router()

    @property
    def host(self) -> str:
        return self.settings.world_host

    @property
    def port(self) -> int:
        return self.settings.world_port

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
        deps = HandlerDeps().bind(session, self.engine)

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
                            packet.kind is PacketKind.XML
                            and XmlAction.VER_CHK.value in packet.raw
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
) -> None:
    gateway = WorldGateway(settings, engine=engine, router=router)
    await gateway.on_connection(reader, writer)


async def serve_world(settings: Settings, *, redis: RedisPort | None = None) -> None:
    owns_redis = redis is None
    # redis.asyncio.Redis structurally satisfies RedisPort.
    client: RedisPort = redis if redis is not None else create_redis(  # type: ignore[assignment]
        settings.validated_redis_url()
    )
    gateway = WorldGateway(settings, redis=client)
    try:
        await gateway.serve()
    finally:
        if owns_redis:
            await client.aclose()
