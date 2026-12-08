"""Buddy find handler (`b#bf`)."""

from __future__ import annotations

from timesio.domain.session import Session
from timesio.domain.world import WorldEngine
from timesio.enums import BuddyAction, FriendshipStatus
from timesio.protocol.codec import DecodedPacket
from timesio.protocol.handlers.buddy import BuddyFindBody
from timesio.protocol.handlers.buddy.router import buddy_router
from timesio.protocol.packets import BuddyFindPacket


def _room_id(session: Session, packet: DecodedPacket) -> int:
    if packet.room_id is not None:
        return packet.room_id
    if session.player is not None and session.player.room_id is not None:
        return session.player.room_id
    return -1


def _live_place_ext_id(engine: WorldEngine, friend_id: int) -> int | None:
    """Prefer same-world live room ``ext_id`` when the buddy is attached here."""
    other = engine.players.get(friend_id)
    if other is None or other.player is None:
        return None
    room = engine.rooms.room_of(friend_id)
    if room is None:
        return None
    return int(room.ext_id)


@buddy_router.on(BuddyAction.BUDDY_FIND)
async def find_buddy(
    body: BuddyFindBody,
    packet: DecodedPacket,
    session: Session,
    engine: WorldEngine,
) -> None:
    """``b#bf`` — return an online accepted buddy's place ``ext_id`` (silent otherwise)."""
    player = session.player
    if player is None or engine.friends is None:
        return
    edge = await engine.friends.get_friendship(player.penguin_id, body.buddy_id)
    if edge is None or edge.status is not FriendshipStatus.ACCEPTED:
        return

    place = _live_place_ext_id(engine, body.buddy_id)
    if place is None:
        place = await engine.friends.find_place_ext_id(player.penguin_id, body.buddy_id)
    if place is None:
        return

    await session.write(
        BuddyFindPacket(
            place_ext_id=place,
            room_id=_room_id(session, packet),
        )
    )


__all__ = ["find_buddy"]
