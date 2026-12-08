"""Mail send handler (`l#ms`)."""

from __future__ import annotations

from timesio.domain.mail import MailError
from timesio.domain.session import Session
from timesio.domain.world import WorldEngine
from timesio.enums import CoinLedgerReason, MailAction, MailSendStatus
from timesio.errors import InsufficientFundsError, WireError
from timesio.protocol.adapters.mail import mail_sent_timestamp
from timesio.protocol.codec import DecodedPacket
from timesio.protocol.handlers.mail import SendMailBody
from timesio.protocol.handlers.mail.router import mail_router
from timesio.protocol.packets import MailReceivedPacket, SendMailPacket


def _room_id(session: Session, packet: DecodedPacket) -> int:
    if packet.room_id is not None:
        return packet.room_id
    if session.player is not None and session.player.room_id is not None:
        return session.player.room_id
    return -1


@mail_router.on(MailAction.SEND_MAIL)
async def send_mail(
    body: SendMailBody,
    packet: DecodedPacket,
    session: Session,
    engine: WorldEngine,
) -> None:
    """``l#ms`` — send a postcard (postal stamp via economy when cost > 0)."""
    player = session.player
    if player is None or engine.mail is None:
        return
    room = _room_id(session, packet)

    crumb = engine.mail.postcard(body.postcard_type_id)
    if crumb is None:
        await session.write(WireError.ITEM_NOT_FOUND.as_packet(room_id=room))
        return

    coins = 0
    if engine.economy is not None:
        coins = await engine.economy.balance(player.penguin_id)

    cost = int(crumb.cost)
    if coins < cost:
        await session.write(
            SendMailPacket(
                coins=coins,
                status=MailSendStatus.INSUFFICIENT_FUNDS,
                room_id=room,
            )
        )
        return

    counts = await engine.mail.start(body.recipient_id)
    if counts.total >= engine.mail.mailbox_capacity:
        await session.write(
            SendMailPacket(
                coins=coins,
                status=MailSendStatus.MAILBOX_FULL,
                room_id=room,
            )
        )
        return

    balance_after = coins
    debited = False
    if engine.economy is not None and cost > 0:
        try:
            entry = await engine.economy.debit(
                player.penguin_id,
                cost,
                reason=CoinLedgerReason.POSTAL_STAMP,
                push=False,
            )
        except InsufficientFundsError:
            await session.write(
                SendMailPacket(
                    coins=coins,
                    status=MailSendStatus.INSUFFICIENT_FUNDS,
                    room_id=room,
                )
            )
            return
        balance_after = entry.balance_after
        debited = True
    elif cost > 0:
        balance_after = coins - cost

    try:
        message = await engine.mail.deliver(
            sender_id=player.penguin_id,
            sender_nickname=player.nickname,
            recipient_id=body.recipient_id,
            postcard_type_id=body.postcard_type_id,
        )
    except MailError as exc:
        if debited and engine.economy is not None and cost > 0:
            await engine.economy.credit(
                player.penguin_id,
                cost,
                reason=CoinLedgerReason.REFUND,
                push=False,
            )
        wire = exc.wire or WireError.ITEM_NOT_FOUND
        await session.write(wire.as_packet(room_id=room))
        return

    recipient = engine.players.get(body.recipient_id)
    if recipient is not None and recipient is not session:
        recip_room = -1
        if recipient.player is not None and recipient.player.room_id is not None:
            recip_room = recipient.player.room_id
        await recipient.write(
            MailReceivedPacket(
                sender_nickname=message.sender_nickname,
                sender_id=player.penguin_id,
                postcard_type_id=message.postcard_type_id,
                details=message.details,
                sent_at=mail_sent_timestamp(message.sent_at),
                mail_id=message.id,
                room_id=recip_room,
            )
        )

    await session.write(
        SendMailPacket(
            coins=balance_after,
            status=MailSendStatus.OK,
            room_id=room,
        )
    )


__all__ = ["send_mail"]
