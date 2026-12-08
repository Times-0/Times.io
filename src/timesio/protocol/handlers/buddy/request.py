"""Buddy request handler (`b#br`)."""

from __future__ import annotations

from timesio.domain.friends import FriendError
from timesio.domain.session import Session
from timesio.domain.world import WorldEngine
from timesio.enums import BuddyAction, FriendshipStatus
from timesio.protocol.codec import DecodedPacket
from timesio.protocol.handlers.buddy import BuddyRequestBody
from timesio.protocol.handlers.buddy.router import buddy_router
from timesio.protocol.packets import BuddyRequestPacket


def _room_id(session: Session, packet: DecodedPacket) -> int:
    if packet.room_id is not None:
        return packet.room_id
    if session.player is not None and session.player.room_id is not None:
        return session.player.room_id
    return -1


def _cache_nickname(engine: WorldEngine, penguin_id: int, nickname: str) -> None:
    if engine.friends is None:
        return
    engine.friends.nicknames.setdefault(penguin_id, nickname)


@buddy_router.on(BuddyAction.BUDDY_REQUEST)
async def request_buddy(
    body: BuddyRequestBody,
    packet: DecodedPacket,
    session: Session,
    engine: WorldEngine,
) -> None:
    """``b#br`` — send a pending buddy request; notify target when online here."""
    player = session.player
    if player is None or engine.friends is None:
        return
    if body.buddy_id == player.penguin_id:
        return

    existing = await engine.friends.get_friendship(player.penguin_id, body.buddy_id)
    if existing is not None and existing.status is FriendshipStatus.ACCEPTED:
        return

    try:
        await engine.friends.add_friend(player.penguin_id, body.buddy_id)
    except FriendError:
        return

    _cache_nickname(engine, player.penguin_id, player.nickname)
    target = engine.players.get(body.buddy_id)
    if target is None or target.player is None:
        return
    await target.write(
        BuddyRequestPacket(
            penguin_id=player.penguin_id,
            nickname=player.nickname,
            room_id=_room_id(target, packet),
        )
    )


__all__ = ["request_buddy"]
