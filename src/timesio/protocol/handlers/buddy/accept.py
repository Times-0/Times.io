"""Buddy accept handler (`b#ba`)."""

from __future__ import annotations

from timesio.domain.session import Session
from timesio.domain.world import WorldEngine
from timesio.enums import BuddyAction
from timesio.protocol.codec import DecodedPacket
from timesio.protocol.handlers.buddy import BuddyAcceptBody
from timesio.protocol.handlers.buddy.router import buddy_router
from timesio.protocol.packets import BuddyAcceptPacket


def _room_id(session: Session, packet: DecodedPacket) -> int:
    if packet.room_id is not None:
        return packet.room_id
    if session.player is not None and session.player.room_id is not None:
        return session.player.room_id
    return -1


def _online_bit(engine: WorldEngine, penguin_id: int) -> int:
    other = engine.players.get(penguin_id)
    return 1 if other is not None and other.player is not None else 0


async def _resolve_nickname(
    engine: WorldEngine,
    penguin_id: int,
    *,
    fallback: str | None = None,
) -> str:
    assert engine.friends is not None
    online = engine.players.get(penguin_id)
    if online is not None and online.player is not None:
        nickname = online.player.nickname
        engine.friends.nicknames.setdefault(penguin_id, nickname)
        return nickname
    resolved = await engine.friends.resolve_nickname(penguin_id)
    if resolved:
        return resolved
    if fallback:
        return fallback
    return str(penguin_id)


@buddy_router.on(BuddyAction.BUDDY_ACCEPT)
async def accept_buddy(
    body: BuddyAcceptBody,
    packet: DecodedPacket,
    session: Session,
    engine: WorldEngine,
) -> None:
    """``b#ba`` — accept inbound pending request; ack both sides when possible."""
    player = session.player
    if player is None or engine.friends is None:
        return

    accepted = await engine.friends.accept_friend(player.penguin_id, body.buddy_id)
    if accepted is None:
        return

    player.friend_ids.add(body.buddy_id)
    requester_nick = await _resolve_nickname(engine, body.buddy_id)
    await session.write(
        BuddyAcceptPacket(
            buddy_id=body.buddy_id,
            nickname=requester_nick,
            online=_online_bit(engine, body.buddy_id),
            room_id=_room_id(session, packet),
        )
    )

    other = engine.players.get(body.buddy_id)
    if other is None or other.player is None:
        return
    other.player.friend_ids.add(player.penguin_id)
    engine.friends.nicknames.setdefault(player.penguin_id, player.nickname)
    await other.write(
        BuddyAcceptPacket(
            buddy_id=player.penguin_id,
            nickname=player.nickname,
            online=1,
            room_id=_room_id(other, packet),
        )
    )


__all__ = ["accept_buddy"]
