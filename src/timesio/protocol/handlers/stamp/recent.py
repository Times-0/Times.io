"""Get recently earned stamps handler (`st#gmres`)."""

from __future__ import annotations

from timesio.domain.session import Session
from timesio.domain.world import WorldEngine
from timesio.enums import StampAction
from timesio.protocol.adapters.stamp import stamp_id_tuple
from timesio.protocol.codec import DecodedPacket
from timesio.protocol.handlers.stamp.router import stamp_router
from timesio.protocol.packets import GetRecentlyEarnedStampsPacket


def _room_id(session: Session, packet: DecodedPacket) -> int:
    if packet.room_id is not None:
        return packet.room_id
    if session.player is not None and session.player.room_id is not None:
        return session.player.room_id
    return -1


@stamp_router.on(StampAction.GET_RECENTLY_EARNED)
async def get_recently_earned_stamps(
    packet: DecodedPacket,
    session: Session,
    engine: WorldEngine,
) -> None:
    """``st#gmres`` — sync recently earned stamps and clear the recent flags."""
    player = session.player
    if player is None or engine.stamps is None:
        return
    stamp_ids = await engine.stamps.consume_recent(player.penguin_id)
    await session.write(
        GetRecentlyEarnedStampsPacket(
            stamp_ids=stamp_id_tuple(stamp_ids),
            room_id=_room_id(session, packet),
        )
    )


__all__ = ["get_recently_earned_stamps"]
