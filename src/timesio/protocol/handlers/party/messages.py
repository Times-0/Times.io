"""Party message-viewed handlers (`party#msgviewed` / ``qcmsgviewed``)."""

from __future__ import annotations

from timesio.domain.session import Session
from timesio.domain.world import WorldEngine
from timesio.enums import PartyAction
from timesio.protocol.codec import DecodedPacket
from timesio.protocol.handlers.party import (
    CommunicatorMessageViewedBody,
    MessageViewedBody,
)
from timesio.protocol.handlers.party.router import party_router


@party_router.on(PartyAction.MESSAGE_VIEWED)
async def mark_message_viewed(
    body: MessageViewedBody,
    packet: DecodedPacket,
    session: Session,
    engine: WorldEngine,
) -> None:
    """``party#msgviewed`` — mark a party dialog message as viewed."""
    del packet
    if session.player is None or engine.party is None:
        return
    await engine.party.mark_message_viewed(session, body.message_index)


@party_router.on(PartyAction.COMMUNICATOR_MESSAGE_VIEWED)
async def mark_communicator_message_viewed(
    body: CommunicatorMessageViewedBody,
    packet: DecodedPacket,
    session: Session,
    engine: WorldEngine,
) -> None:
    """``party#qcmsgviewed`` — mark a communicator message as viewed."""
    del packet
    if session.player is None or engine.party is None:
        return
    await engine.party.mark_communicator_message_viewed(session, body.message_index)


__all__ = [
    "mark_communicator_message_viewed",
    "mark_message_viewed",
]
