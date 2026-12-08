"""Add ignore handler (`n#an`)."""

from __future__ import annotations

from timesio.domain.ignore import IgnoreError
from timesio.domain.session import Session
from timesio.domain.world import WorldEngine
from timesio.enums import IgnoreAction
from timesio.protocol.codec import DecodedPacket
from timesio.protocol.handlers.ignore import AddIgnoreBody
from timesio.protocol.handlers.ignore.router import ignore_router
from timesio.protocol.packets import AddIgnorePacket


def _room_id(session: Session, packet: DecodedPacket) -> int:
    if packet.room_id is not None:
        return packet.room_id
    if session.player is not None and session.player.room_id is not None:
        return session.player.room_id
    return -1


def _online_nickname(engine: WorldEngine, penguin_id: int) -> str | None:
    other = engine.players.get(penguin_id)
    if other is None or other.player is None:
        return None
    return other.player.nickname


@ignore_router.on(IgnoreAction.ADD_IGNORE)
async def add_ignore(
    body: AddIgnoreBody,
    packet: DecodedPacket,
    session: Session,
    engine: WorldEngine,
) -> None:
    """``n#an`` — add a penguin to the ignore list."""
    player = session.player
    if player is None or engine.ignore is None:
        return
    nickname = _online_nickname(engine, body.ignored_id)
    try:
        entry = await engine.ignore.add(
            player.penguin_id,
            body.ignored_id,
            nickname=nickname,
        )
    except IgnoreError:
        return
    if entry is None:
        return
    await session.write(
        AddIgnorePacket(
            ignored_id=entry.ignored_id,
            nickname=entry.nickname,
            room_id=_room_id(session, packet),
        )
    )


__all__ = ["add_ignore"]
