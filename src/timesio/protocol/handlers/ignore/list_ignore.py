"""Get ignore list handler (`n#gn`)."""

from __future__ import annotations

from timesio.domain.session import Session
from timesio.domain.world import WorldEngine
from timesio.enums import IgnoreAction
from timesio.protocol.adapters.ignore import ignore_row_tokens
from timesio.protocol.codec import DecodedPacket
from timesio.protocol.handlers.ignore.router import ignore_router
from timesio.protocol.packets import GetIgnoreListPacket


def _room_id(session: Session, packet: DecodedPacket) -> int:
    if packet.room_id is not None:
        return packet.room_id
    if session.player is not None and session.player.room_id is not None:
        return session.player.room_id
    return -1


@ignore_router.on(IgnoreAction.GET_IGNORE)
async def get_ignore_list(
    packet: DecodedPacket,
    session: Session,
    engine: WorldEngine,
) -> None:
    """``n#gn`` — list ignore edges as ``id|nickname`` rows."""
    player = session.player
    if player is None or engine.ignore is None:
        return
    entries = await engine.ignore.list_ignore(player.penguin_id)
    await session.write(
        GetIgnoreListPacket(
            rows=ignore_row_tokens(entries),
            room_id=_room_id(session, packet),
        )
    )


__all__ = ["get_ignore_list"]
