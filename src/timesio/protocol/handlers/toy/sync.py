"""Re-send open toys to a joiner (room / igloo enter)."""

from __future__ import annotations

from timesio.domain.session import Session
from timesio.domain.world import WorldEngine
from timesio.protocol.packets import AddToyPacket


async def sync_open_toys(session: Session, engine: WorldEngine) -> None:
    """Send ``at`` for every other occupant who still has a book / toy open."""
    player = session.player
    if player is None or player.room_id is None:
        return
    room = engine.rooms.get_by_internal(player.room_id)
    if room is None:
        return
    for other in room.occupants.values():
        other_player = other.player
        if other_player is None or other_player.open_toy_id is None:
            continue
        if other.session_id == session.session_id:
            continue
        await session.write(
            AddToyPacket(
                penguin_id=other_player.penguin_id,
                toy_id=other_player.open_toy_id,
                room_id=room.internal_id,
            )
        )


__all__ = ["sync_open_toys"]
