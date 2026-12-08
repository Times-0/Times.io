"""Remove ignore handler (`n#rn`)."""

from __future__ import annotations

from timesio.domain.session import Session
from timesio.domain.world import WorldEngine
from timesio.enums import IgnoreAction
from timesio.protocol.codec import DecodedPacket
from timesio.protocol.handlers.ignore import RemoveIgnoreBody
from timesio.protocol.handlers.ignore.router import ignore_router
from timesio.protocol.packets import RemoveIgnorePacket


def _room_id(session: Session, packet: DecodedPacket) -> int:
    if packet.room_id is not None:
        return packet.room_id
    if session.player is not None and session.player.room_id is not None:
        return session.player.room_id
    return -1


@ignore_router.on(IgnoreAction.REMOVE_IGNORE)
async def remove_ignore(
    body: RemoveIgnoreBody,
    packet: DecodedPacket,
    session: Session,
    engine: WorldEngine,
) -> None:
    """``n#rn`` — remove a penguin from the ignore list."""
    player = session.player
    if player is None or engine.ignore is None:
        return
    removed = await engine.ignore.remove(player.penguin_id, body.ignored_id)
    if not removed:
        return
    await session.write(
        RemoveIgnorePacket(
            ignored_id=body.ignored_id,
            room_id=_room_id(session, packet),
        )
    )


__all__ = ["remove_ignore"]
