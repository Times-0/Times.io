"""Remove / close toy handler (`t#rt`)."""

from __future__ import annotations

from timesio.domain.session import Session
from timesio.domain.world import WorldEngine
from timesio.enums import ToyAction
from timesio.protocol.codec import DecodedPacket
from timesio.protocol.handlers.toy.router import toy_router
from timesio.protocol.packets import RemoveToyPacket


def _room_id(session: Session, packet: DecodedPacket) -> int:
    if packet.room_id is not None:
        return packet.room_id
    if session.player is not None and session.player.room_id is not None:
        return session.player.room_id
    return -1


@toy_router.on(ToyAction.REMOVE_TOY)
async def remove_toy(
    packet: DecodedPacket,
    session: Session,
    engine: WorldEngine,
) -> None:
    """``t#rt`` — close the open toy / book; broadcast to the room."""
    player = session.player
    if player is None or engine.toys is None:
        return
    if player.open_toy_id is None:
        return

    player.open_toy_id = None
    room = (
        None
        if player.room_id is None
        else engine.rooms.get_by_internal(player.room_id)
    )
    outbound = RemoveToyPacket(
        penguin_id=player.penguin_id,
        room_id=room.internal_id if room is not None else _room_id(session, packet),
    )
    if room is None:
        await session.write(outbound)
        return
    await engine.rooms.broadcast(room, outbound)


__all__ = ["remove_toy"]
