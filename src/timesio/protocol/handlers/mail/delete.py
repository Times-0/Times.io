"""Mail delete handlers (`l#md` / `l#mdp`)."""

from __future__ import annotations

from timesio.domain.session import Session
from timesio.domain.world import WorldEngine
from timesio.enums import MailAction
from timesio.protocol.codec import DecodedPacket
from timesio.protocol.handlers.mail import DeleteMailBody, DeleteMailFromPlayerBody
from timesio.protocol.handlers.mail.router import mail_router
from timesio.protocol.packets import DeleteMailFromPlayerPacket


def _room_id(session: Session, packet: DecodedPacket) -> int:
    if packet.room_id is not None:
        return packet.room_id
    if session.player is not None and session.player.room_id is not None:
        return session.player.room_id
    return -1


@mail_router.on(MailAction.DELETE_MAIL)
async def delete_mail(
    body: DeleteMailBody,
    packet: DecodedPacket,
    session: Session,
    engine: WorldEngine,
) -> None:
    """``l#md`` — delete one mailbox row (silent ack)."""
    del packet
    player = session.player
    if player is None or engine.mail is None:
        return
    await engine.mail.delete(player.penguin_id, body.mail_id)


@mail_router.on(MailAction.DELETE_MAIL_FROM_PLAYER)
async def delete_mail_from_player(
    body: DeleteMailFromPlayerBody,
    packet: DecodedPacket,
    session: Session,
    engine: WorldEngine,
) -> None:
    """``l#mdp`` — delete all mail from a sender; reply with remaining count."""
    player = session.player
    if player is None or engine.mail is None:
        return
    counts = await engine.mail.delete_from_player(player.penguin_id, body.sender_id)
    await session.write(
        DeleteMailFromPlayerPacket(
            remaining=counts.total,
            room_id=_room_id(session, packet),
        )
    )


__all__ = ["delete_mail", "delete_mail_from_player"]
