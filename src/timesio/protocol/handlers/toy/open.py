"""Add / open toy handler (`t#at`)."""

from __future__ import annotations

from timesio.domain.session import Session
from timesio.domain.toy import ToyError
from timesio.domain.world import WorldEngine
from timesio.enums import ToyAction
from timesio.protocol.codec import DecodedPacket
from timesio.protocol.handlers.toy import AddToyBody
from timesio.protocol.handlers.toy.router import toy_router
from timesio.protocol.packets import AddToyPacket


def _room_id(session: Session, packet: DecodedPacket) -> int:
    if packet.room_id is not None:
        return packet.room_id
    if session.player is not None and session.player.room_id is not None:
        return session.player.room_id
    return -1


@toy_router.on(ToyAction.ADD_TOY)
async def add_toy(
    body: AddToyBody,
    packet: DecodedPacket,
    session: Session,
    engine: WorldEngine,
) -> None:
    """``t#at`` — open a owned toy / redemption book; broadcast to the room."""
    player = session.player
    if player is None or engine.toys is None:
        return
    try:
        toy_id = await engine.toys.open_toy(
            player.penguin_id,
            body.toy_id,
            clothing_inventory=player.inventory,
        )
    except ToyError:
        return

    player.open_toy_id = toy_id
    room = (
        None
        if player.room_id is None
        else engine.rooms.get_by_internal(player.room_id)
    )
    outbound = AddToyPacket(
        penguin_id=player.penguin_id,
        toy_id=toy_id,
        room_id=room.internal_id if room is not None else _room_id(session, packet),
    )
    if room is None:
        await session.write(outbound)
        return
    await engine.rooms.broadcast(room, outbound)


__all__ = ["add_toy"]
