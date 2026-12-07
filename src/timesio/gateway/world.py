"""World gateway skeleton: NUL framing + WorldEngine join/leave hooks."""

from __future__ import annotations

import asyncio
import uuid

from timesio.domain.player import Capability, PlayerRuntime
from timesio.domain.room import RoomError
from timesio.domain.session import Session
from timesio.domain.world import WorldEngine
from timesio.gateway.framing import NULFramer
from timesio.infra.config import Settings
from timesio.protocol.codec import (
    PacketKind,
    build_policy_response,
    decode_packet,
    encode_error,
)


async def handle_world_connection(
    reader: asyncio.StreamReader,
    writer: asyncio.StreamWriter,
    settings: Settings,
    engine: WorldEngine,
) -> None:
    framer = NULFramer(reader, writer)
    session = Session(session_id=str(uuid.uuid4()), send=framer.write)

    try:
        if engine.is_full():
            await framer.write(encode_error(211))
            return

        async for line in framer.lines():
            packet = decode_packet(line)
            if packet.kind is PacketKind.POLICY:
                await framer.write(build_policy_response(settings.world_port))
                continue

            if packet.action == "verChk" or (
                packet.kind is PacketKind.XML and "verChk" in packet.raw
            ):
                # World may see policy/verChk depending on client path.
                continue

            # Stub world login: `%xt%r%ls%-1%<id>%<token>%` style not fully parsed yet.
            # For the skeleton, accept XT `j#js` after a synthetic attach when args present.
            if packet.category == "j" and packet.handler == "js":
                if session.player is None:
                    # Temporary: bind from j#js args[0] as penguin id for harnesses.
                    penguin_id = int(packet.args[0]) if packet.args else 1
                    player = PlayerRuntime(
                        penguin_id=penguin_id,
                        nickname=f"p{penguin_id}",
                        capability=Capability.AS3,
                    )
                    err = engine.attach_session(session, player)
                    if err is not None:
                        await framer.write(err)
                        return
                await engine.join_server(session)
                continue

            if packet.category == "j" and packet.handler == "jr":
                if session.player is None:
                    await framer.write(encode_error(101))
                    continue
                # args: x, y, ext_id (behavior: set xy then join by ext)
                if len(packet.args) < 3:
                    continue
                x, y, ext = int(packet.args[0]), int(packet.args[1]), int(packet.args[2])
                result = await engine.rooms.join(session, ext, x=x, y=y)
                if isinstance(result, RoomError):
                    await framer.write(engine.rooms.error_packet(result))
                continue

            if packet.category == "u" and packet.handler == "h":
                room_id = packet.room_id if packet.room_id is not None else -1
                await framer.write(f"%xt%h%{room_id}%")
                continue
    except TimeoutError:
        return
    finally:
        await engine.disconnect(session)
        framer.close()
        await framer.wait_closed()


async def serve_world(settings: Settings) -> None:
    engine = WorldEngine(
        world_id=settings.world_id,
        capacity=settings.world_capacity,
        default_room_ext_id=settings.default_room_ext_id,
    )
    server = await asyncio.start_server(
        lambda r, w: handle_world_connection(r, w, settings, engine),
        host=settings.world_host,
        port=settings.world_port,
    )
    async with server:
        await server.serve_forever()
