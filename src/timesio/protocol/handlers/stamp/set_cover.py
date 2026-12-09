"""Set stamp book cover handler (`st#ssbcd`)."""

from __future__ import annotations

from timesio.domain.session import Session
from timesio.domain.stamp_cover import StampCoverError
from timesio.domain.world import WorldEngine
from timesio.enums import StampAction
from timesio.protocol.adapters.stamp import parse_set_cover_args
from timesio.protocol.codec import DecodedPacket
from timesio.protocol.handlers.stamp.router import stamp_router
from timesio.protocol.packets import SetStampBookCoverPacket


@stamp_router.on(StampAction.SET_STAMP_BOOK_COVER)
async def set_stamp_book_cover(
    packet: DecodedPacket,
    session: Session,
    engine: WorldEngine,
) -> None:
    """``st#ssbcd`` — replace own stamp-book cover theme + placements.

    Variable-length placement args are parsed from the raw packet (same pattern
    as igloo ``g#ur``). Invalid / unauthorized covers are silent no-ops.
    """
    player = session.player
    if player is None or engine.stamp_covers is None:
        return

    parsed = parse_set_cover_args(packet.args)
    if parsed is None:
        return
    color, highlight, pattern, icon, placements = parsed

    try:
        await engine.stamp_covers.set_cover(
            player.penguin_id,
            color=color,
            highlight=highlight,
            pattern=pattern,
            icon=icon,
            placements=placements,
        )
    except StampCoverError:
        # Clean-room Houdini contract: invalid cover is a silent no-op.
        return

    room_id = -1
    if packet.room_id is not None:
        room_id = packet.room_id
    elif player.room_id is not None:
        room_id = player.room_id
    await session.write(SetStampBookCoverPacket(room_id=room_id))


__all__ = ["set_stamp_book_cover"]
