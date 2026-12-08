"""Buddy remove handler (`b#rb`)."""

from __future__ import annotations

from timesio.domain.session import Session
from timesio.domain.world import WorldEngine
from timesio.enums import BuddyAction
from timesio.protocol.codec import DecodedPacket
from timesio.protocol.handlers.buddy import BuddyRemoveBody
from timesio.protocol.handlers.buddy.router import buddy_router
from timesio.protocol.packets import RemoveBuddyPacket


def _room_id(session: Session, packet: DecodedPacket) -> int:
    if packet.room_id is not None:
        return packet.room_id
    if session.player is not None and session.player.room_id is not None:
        return session.player.room_id
    return -1


@buddy_router.on(BuddyAction.BUDDY_REMOVE)
async def remove_buddy(
    body: BuddyRemoveBody,
    packet: DecodedPacket,
    session: Session,
    engine: WorldEngine,
) -> None:
    """``b#rb`` — drop both directed edges; notify the other player when online."""
    player = session.player
    if player is None or engine.friends is None:
        return

    removed = await engine.friends.remove_friend(player.penguin_id, body.buddy_id)
    if removed <= 0:
        return

    player.friend_ids.discard(body.buddy_id)
    await session.write(
        RemoveBuddyPacket(
            buddy_id=body.buddy_id,
            room_id=_room_id(session, packet),
        )
    )

    other = engine.players.get(body.buddy_id)
    if other is None or other.player is None:
        return
    other.player.friend_ids.discard(player.penguin_id)
    await other.write(
        RemoveBuddyPacket(
            buddy_id=player.penguin_id,
            room_id=_room_id(other, packet),
        )
    )


__all__ = ["remove_buddy"]
