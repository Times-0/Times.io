"""Get player stamps handler (`st#gps`)."""

from __future__ import annotations

from timesio.domain.session import Session
from timesio.domain.world import WorldEngine
from timesio.enums import StampAction
from timesio.protocol.adapters.stamp import stamp_id_tuple
from timesio.protocol.codec import DecodedPacket
from timesio.protocol.handlers.stamp import GetPlayerStampsBody
from timesio.protocol.handlers.stamp.router import stamp_router
from timesio.protocol.packets import GetPlayerStampsPacket


def _room_id(session: Session, packet: DecodedPacket) -> int:
    if packet.room_id is not None:
        return packet.room_id
    if session.player is not None and session.player.room_id is not None:
        return session.player.room_id
    return -1


@stamp_router.on(StampAction.GET_PLAYER_STAMPS)
async def get_player_stamps(
    body: GetPlayerStampsBody,
    packet: DecodedPacket,
    session: Session,
    engine: WorldEngine,
) -> None:
    """``st#gps`` — list earned stamp ids for a penguin (self or other)."""
    if session.player is None or engine.stamps is None:
        return
    stamp_ids = await engine.stamps.list_stamp_ids(body.penguin_id)
    await session.write(
        GetPlayerStampsPacket(
            penguin_id=body.penguin_id,
            stamp_ids=stamp_id_tuple(stamp_ids),
            room_id=_room_id(session, packet),
        )
    )


__all__ = ["get_player_stamps"]
