"""Join redemption surface handler (`red#rjs`)."""

from __future__ import annotations

from timesio.domain.redeem import REDEEM_SERVER_NAME
from timesio.domain.session import Session
from timesio.domain.world import WorldEngine
from timesio.enums import RedeemAction
from timesio.protocol.codec import DecodedPacket
from timesio.protocol.handlers.redeem.router import redeem_router
from timesio.protocol.packets import JoinRedeemPacket


def _room_id(session: Session, packet: DecodedPacket) -> int:
    if packet.room_id is not None:
        return packet.room_id
    if session.player is not None and session.player.room_id is not None:
        return session.player.room_id
    return -1


@redeem_router.on(RedeemAction.JOIN_REDEEM)
async def join_redeem(
    packet: DecodedPacket,
    session: Session,
    engine: WorldEngine,
) -> None:
    """``red#rjs`` — open redeem UI; list previously redeemed books."""
    player = session.player
    if player is None or engine.redeem is None:
        return
    result = await engine.redeem.join(
        player.penguin_id,
        is_member=player.is_member,
    )
    books = ",".join(str(book_id) for book_id in result.redeemed_book_ids)
    await session.write(
        JoinRedeemPacket(
            redeemed_books=books,
            server_name=result.server_name or REDEEM_SERVER_NAME,
            is_member=1 if result.is_member else 0,
            room_id=_room_id(session, packet),
        )
    )


__all__ = ["join_redeem"]
