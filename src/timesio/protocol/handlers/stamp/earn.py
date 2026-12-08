"""Send stamp earned handler (`st#sse`)."""

from __future__ import annotations

from timesio.domain.session import Session
from timesio.domain.stamp import StampError
from timesio.domain.world import WorldEngine
from timesio.enums import StampAction
from timesio.protocol.codec import DecodedPacket
from timesio.protocol.handlers.stamp import EarnStampBody
from timesio.protocol.handlers.stamp.router import stamp_router
from timesio.protocol.packets import StampEarnedPacket


def _room_id(session: Session, packet: DecodedPacket) -> int:
    if packet.room_id is not None:
        return packet.room_id
    if session.player is not None and session.player.room_id is not None:
        return session.player.room_id
    return -1


@stamp_router.on(StampAction.SEND_STAMP_EARNED)
async def send_stamp_earned(
    body: EarnStampBody,
    packet: DecodedPacket,
    session: Session,
    engine: WorldEngine,
) -> None:
    """``st#sse`` — award a catalog stamp; notify with ``aabs`` when newly earned."""
    player = session.player
    if player is None or engine.stamps is None:
        return
    try:
        earned = await engine.stamps.earn(player.penguin_id, body.stamp_id)
    except StampError:
        return
    if earned is None:
        return
    await session.write(
        StampEarnedPacket(
            stamp_id=earned.stamp_id,
            room_id=_room_id(session, packet),
        )
    )


__all__ = ["send_stamp_earned"]
