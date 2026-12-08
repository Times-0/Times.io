"""Puffle presence broadcasts (`p#pm` / `p#ps`)."""

from __future__ import annotations

from timesio.domain.session import Session
from timesio.domain.world import WorldEngine
from timesio.enums import PuffleAction
from timesio.protocol.codec import DecodedPacket
from timesio.protocol.handlers.puffle import MovePuffleBody, PuffleFrameBody
from timesio.protocol.handlers.puffle.router import puffle_router
from timesio.protocol.packets import MovePufflePacket, PuffleFramePacket


async def _require_owned(
    engine: WorldEngine,
    session: Session,
    puffle_id: int,
) -> bool:
    player = session.player
    if player is None or engine.puffles is None:
        return False
    owned = await engine.puffles.get_owned(player.penguin_id, puffle_id)
    return owned is not None


@puffle_router.on(PuffleAction.MOVE)
async def move_puffle(
    body: MovePuffleBody,
    packet: DecodedPacket,
    session: Session,
    engine: WorldEngine,
) -> None:
    if not await _require_owned(engine, session, body.puffle_id):
        return
    player = session.player
    assert player is not None
    room = engine.rooms.room_of(player.penguin_id)
    room_id = packet.room_id if packet.room_id is not None else (
        room.internal_id if room is not None else -1
    )
    ack = MovePufflePacket(
        room_id=room_id,
        puffle_id=body.puffle_id,
        x=body.x,
        y=body.y,
    )
    if room is None:
        await session.write(ack)
        return
    await engine.rooms.broadcast(room, ack)


@puffle_router.on(PuffleAction.FRAME)
async def puffle_frame(
    body: PuffleFrameBody,
    packet: DecodedPacket,
    session: Session,
    engine: WorldEngine,
) -> None:
    if not await _require_owned(engine, session, body.puffle_id):
        return
    player = session.player
    assert player is not None
    room = engine.rooms.room_of(player.penguin_id)
    room_id = packet.room_id if packet.room_id is not None else (
        room.internal_id if room is not None else -1
    )
    ack = PuffleFramePacket(
        room_id=room_id,
        puffle_id=body.puffle_id,
        frame=body.frame,
    )
    if room is None:
        await session.write(ack)
        return
    await engine.rooms.broadcast(room, ack)


__all__ = ["move_puffle", "puffle_frame"]
