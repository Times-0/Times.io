"""Shared room-id resolution for music-track handlers."""

from __future__ import annotations

from timesio.domain.session import Session
from timesio.protocol.codec import DecodedPacket


def room_id_for(session: Session, packet: DecodedPacket) -> int:
    if packet.room_id is not None:
        return packet.room_id
    if session.player is not None and session.player.room_id is not None:
        return session.player.room_id
    return -1


__all__ = ["room_id_for"]
