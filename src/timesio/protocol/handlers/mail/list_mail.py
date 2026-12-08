"""Mail list handler (`l#mg`)."""

from __future__ import annotations

from timesio.domain.session import Session
from timesio.domain.world import WorldEngine
from timesio.enums import MailAction
from timesio.protocol.adapters.mail import mail_row_tokens
from timesio.protocol.codec import DecodedPacket
from timesio.protocol.handlers.mail.router import mail_router
from timesio.protocol.packets import GetMailPacket


def _room_id(session: Session, packet: DecodedPacket) -> int:
    if packet.room_id is not None:
        return packet.room_id
    if session.player is not None and session.player.room_id is not None:
        return session.player.room_id
    return -1


@mail_router.on(MailAction.GET_MAIL)
async def get_mail(
    packet: DecodedPacket,
    session: Session,
    engine: WorldEngine,
) -> None:
    """``l#mg`` — list mailbox rows (newest first)."""
    player = session.player
    if player is None or engine.mail is None:
        return
    messages = await engine.mail.list_mail(player.penguin_id)
    await session.write(
        GetMailPacket(
            rows=mail_row_tokens(messages),
            room_id=_room_id(session, packet),
        )
    )


__all__ = ["get_mail"]
