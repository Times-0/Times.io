"""World gateway: NUL framing + typed PacketRouter into WorldEngine."""

from __future__ import annotations

import asyncio
import uuid

from timesio.domain.session import Session
from timesio.domain.world import WorldEngine
from timesio.enums import PacketKind
from timesio.errors import WireError
from timesio.gateway.framing import NULFramer
from timesio.infra.config import Settings
from timesio.protocol.codec import build_policy_response, decode_packet
from timesio.protocol.handlers import build_world_router
from timesio.protocol.router import HandlerDeps, PacketRouter


async def handle_world_connection(
    reader: asyncio.StreamReader,
    writer: asyncio.StreamWriter,
    settings: Settings,
    engine: WorldEngine,
    router: PacketRouter | None = None,
) -> None:
    framer = NULFramer(reader, writer)
    session = Session(session_id=str(uuid.uuid4()), send=framer.write)
    packet_router = router or build_world_router()
    deps = HandlerDeps().bind(session, engine)

    try:
        if engine.is_full():
            await framer.write(WireError.WORLD_FULL.as_packet())
            return

        async for line in framer.lines():
            packet = decode_packet(line)
            if packet.kind is PacketKind.POLICY:
                await framer.write(build_policy_response(settings.world_port))
                continue

            if packet.action == "verChk" or (
                packet.kind is PacketKind.XML and "verChk" in packet.raw
            ):
                continue

            handled = await packet_router.dispatch(
                session.phase,
                packet,
                deps,
                session=session,
            )
            if handled:
                continue
    except TimeoutError:
        return
    finally:
        await engine.disconnect(session)
        framer.close()
        await framer.wait_closed()


async def serve_world(settings: Settings) -> None:
    """Run the world TCP listener; connections share one WorldEngine instance."""
    engine = WorldEngine(
        world_id=settings.world_id,
        capacity=settings.world_capacity,
        default_room_ext_id=settings.default_room_ext_id,
    )
    router = build_world_router()

    async def _on_connect(reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        await handle_world_connection(reader, writer, settings, engine, router)

    server = await asyncio.start_server(
        _on_connect,
        host=settings.world_host,
        port=settings.world_port,
    )
    async with server:
        await server.serve_forever()
