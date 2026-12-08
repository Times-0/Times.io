"""Igloo furniture layout handler (`g#ur`) — place / move / remove via replace."""

from __future__ import annotations

from timesio.domain.furniture import FurnitureError
from timesio.domain.session import Session
from timesio.domain.world import WorldEngine
from timesio.enums import IglooAction
from timesio.protocol.adapters.furniture import parse_furniture_args
from timesio.protocol.codec import DecodedPacket
from timesio.protocol.handlers.igloo.router import igloo_router


def _room_id(session: Session, packet: DecodedPacket) -> int:
    if packet.room_id is not None:
        return packet.room_id
    if session.player is not None and session.player.room_id is not None:
        return session.player.room_id
    return -1


@igloo_router.on(IglooAction.UPDATE_FURNITURE)
async def update_furniture(
    packet: DecodedPacket,
    session: Session,
    engine: WorldEngine,
) -> None:
    """``g#ur`` — replace igloo furniture layout (place/move/remove).

    Clients send the full placement list; empty args clear the layout.
    Owner must be in their own igloo room.
    """
    player = session.player
    if player is None or engine.furniture is None or engine.igloos is None:
        return

    room = engine.rooms.room_of(player.penguin_id)
    if room is None or not room.is_igloo or room.owner_id != player.penguin_id:
        return

    placements = parse_furniture_args(packet.args)
    if placements is None:
        return

    try:
        await engine.furniture.replace_layout(player.penguin_id, placements)
    except FurnitureError as exc:
        await session.write(exc.wire.as_packet(room_id=_room_id(session, packet)))


__all__ = ["update_furniture"]
