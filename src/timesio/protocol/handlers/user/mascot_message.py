"""Mascot scripted-message handler (`u#sma`)."""

from __future__ import annotations

from timesio.domain.session import Session
from timesio.domain.world import WorldEngine
from timesio.enums import ConnectionPhase, UserAction
from timesio.protocol.codec import DecodedPacket
from timesio.protocol.handlers.user import SendMascotMessageBody
from timesio.protocol.handlers.user.router import user_router


@user_router.on(UserAction.SEND_MASCOT_MESSAGE, phases=(ConnectionPhase.WORLD,))
async def send_mascot_message(
    body: SendMascotMessageBody,
    packet: DecodedPacket,
    session: Session,
    engine: WorldEngine,
) -> None:
    """``u#sma`` — room broadcast ``sma`` when the sender is a mascot."""
    del packet
    await engine.rooms.send_mascot_message(session, body.message_id)


__all__ = ["send_mascot_message"]
