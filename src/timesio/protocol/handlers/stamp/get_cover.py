"""Get stamp book cover handler (`st#gsbcd`)."""

from __future__ import annotations

from timesio.domain.session import Session
from timesio.domain.world import WorldEngine
from timesio.enums import StampAction
from timesio.protocol.adapters.stamp import cover_placement_tokens
from timesio.protocol.codec import DecodedPacket
from timesio.protocol.handlers.stamp import GetStampBookCoverBody
from timesio.protocol.handlers.stamp.router import stamp_router
from timesio.protocol.packets import GetStampBookCoverPacket


def _room_id(session: Session, packet: DecodedPacket) -> int:
    if packet.room_id is not None:
        return packet.room_id
    if session.player is not None and session.player.room_id is not None:
        return session.player.room_id
    return -1


@stamp_router.on(StampAction.GET_STAMP_BOOK_COVER)
async def get_stamp_book_cover(
    body: GetStampBookCoverBody,
    packet: DecodedPacket,
    session: Session,
    engine: WorldEngine,
) -> None:
    """``st#gsbcd`` — load stamp-book cover theme + placements for a penguin."""
    if session.player is None or engine.stamp_covers is None:
        return
    cover = await engine.stamp_covers.get(body.penguin_id)
    await session.write(
        GetStampBookCoverPacket(
            color=cover.color,
            highlight=cover.highlight,
            pattern=cover.pattern,
            icon=cover.icon,
            placements=cover_placement_tokens(cover),
            room_id=_room_id(session, packet),
        )
    )


__all__ = ["get_stamp_book_cover"]
