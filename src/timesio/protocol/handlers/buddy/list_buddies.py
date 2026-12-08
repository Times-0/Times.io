"""Get buddies handler (`b#gb`)."""

from __future__ import annotations

from timesio.domain.session import Session
from timesio.domain.world import WorldEngine
from timesio.enums import BuddyAction
from timesio.protocol.adapters.buddy import buddy_row_tokens
from timesio.protocol.codec import DecodedPacket
from timesio.protocol.handlers.buddy.router import buddy_router
from timesio.protocol.packets import GetBuddiesPacket


def _room_id(session: Session, packet: DecodedPacket) -> int:
    if packet.room_id is not None:
        return packet.room_id
    if session.player is not None and session.player.room_id is not None:
        return session.player.room_id
    return -1


@buddy_router.on(BuddyAction.GET_BUDDIES)
async def get_buddies(
    packet: DecodedPacket,
    session: Session,
    engine: WorldEngine,
) -> None:
    """``b#gb`` — list accepted friends as ``id|nickname|online`` rows."""
    player = session.player
    if player is None or engine.friends is None:
        return
    entries = await engine.friends.list_buddy_entries(player.penguin_id)
    player.friend_ids = {entry.friend_id for entry in entries}
    await session.write(
        GetBuddiesPacket(
            rows=buddy_row_tokens(entries),
            room_id=_room_id(session, packet),
        )
    )


__all__ = ["get_buddies"]
