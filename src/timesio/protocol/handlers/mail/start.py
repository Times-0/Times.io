"""Mail start handler (`l#mst`)."""

from __future__ import annotations

from timesio.domain.session import Session
from timesio.domain.world import WorldEngine
from timesio.enums import MailAction
from timesio.protocol.codec import DecodedPacket
from timesio.protocol.handlers.mail.router import mail_router
from timesio.protocol.packets import StartMailPacket


def _room_id(session: Session, packet: DecodedPacket) -> int:
    if packet.room_id is not None:
        return packet.room_id
    if session.player is not None and session.player.room_id is not None:
        return session.player.room_id
    return -1


@mail_router.on(MailAction.START_MAIL)
async def start_mail(
    packet: DecodedPacket,
    session: Session,
    engine: WorldEngine,
) -> None:
    """``l#mst`` — unread + total mailbox counts."""
    player = session.player
    if player is None or engine.mail is None:
        return
    counts = await engine.mail.start(player.penguin_id)
    await session.write(
        StartMailPacket(
            unread=counts.unread,
            total=counts.total,
            room_id=_room_id(session, packet),
        )
    )


__all__ = ["start_mail"]
