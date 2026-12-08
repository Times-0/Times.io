"""Mail checked / mark-read handler (`l#mc`)."""

from __future__ import annotations

from timesio.domain.session import Session
from timesio.domain.world import WorldEngine
from timesio.enums import MailAction
from timesio.protocol.codec import DecodedPacket
from timesio.protocol.handlers.mail.router import mail_router


@mail_router.on(MailAction.MAIL_CHECKED)
async def mail_checked(
    packet: DecodedPacket,
    session: Session,
    engine: WorldEngine,
) -> None:
    """``l#mc`` — mark all mailbox rows as opened (no outbound ack)."""
    del packet  # room/raw unused; mark-read is silent on the wire
    player = session.player
    if player is None or engine.mail is None:
        return
    await engine.mail.mark_read(player.penguin_id)


__all__ = ["mail_checked"]
