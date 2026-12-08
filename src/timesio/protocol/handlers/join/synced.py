"""``j#grs`` get-room-synced (re-send place onAdd) handler."""

from __future__ import annotations

from timesio.domain.session import Session
from timesio.domain.world import WorldEngine
from timesio.enums import JoinAction
from timesio.protocol.codec import DecodedPacket
from timesio.protocol.handlers.join.router import join_router


@join_router.on(JoinAction.GET_ROOM_SYNCED)
async def get_room_synced(
    packet: DecodedPacket,
    session: Session,
    engine: WorldEngine,
) -> None:
    del packet
    if session.player is None:
        return
    await engine.rooms.resync(session)


__all__ = ["get_room_synced"]
