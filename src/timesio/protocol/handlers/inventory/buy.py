"""Inventory buy handler (`i#ai`)."""

from __future__ import annotations

from timesio.domain.inventory import InventoryError
from timesio.domain.session import Session
from timesio.domain.world import WorldEngine
from timesio.enums import CoinLedgerReason, InventoryAction
from timesio.errors import InsufficientFundsError, WireError
from timesio.protocol.codec import DecodedPacket
from timesio.protocol.handlers.inventory import AddItemBody
from timesio.protocol.handlers.inventory.router import inventory_router
from timesio.protocol.packets import AddItemPacket


def _room_id(session: Session, packet: DecodedPacket) -> int:
    if packet.room_id is not None:
        return packet.room_id
    if session.player is not None and session.player.room_id is not None:
        return session.player.room_id
    return -1


@inventory_router.on(InventoryAction.ADD_ITEM)
async def add_item(
    body: AddItemBody,
    packet: DecodedPacket,
    session: Session,
    engine: WorldEngine,
) -> None:
    """``i#ai`` — buy a clothing item from the content catalog."""
    player = session.player
    if player is None or engine.inventory is None:
        return

    crumb = engine.inventory.item(body.item_id)
    if crumb is None:
        await session.write(WireError.ITEM_NOT_FOUND.as_packet(room_id=_room_id(session, packet)))
        return

    coins = 0
    if engine.economy is not None and crumb.cost > 0:
        try:
            entry = await engine.economy.debit(
                player.penguin_id,
                crumb.cost,
                reason=CoinLedgerReason.PURCHASE,
                push=False,
            )
        except InsufficientFundsError:
            await session.write(
                WireError.INSUFFICIENT_FUNDS.as_packet(room_id=_room_id(session, packet))
            )
            return
        coins = entry.balance_after
    elif engine.economy is not None:
        coins = await engine.economy.balance(player.penguin_id)

    try:
        await engine.inventory.buy(
            player.penguin_id,
            body.item_id,
            is_member=player.is_member,
        )
    except InventoryError as exc:
        if engine.economy is not None and crumb.cost > 0:
            await engine.economy.credit(
                player.penguin_id,
                crumb.cost,
                reason=CoinLedgerReason.REFUND,
                push=False,
            )
        await session.write(exc.wire.as_packet(room_id=_room_id(session, packet)))
        return

    player.inventory.add(body.item_id)
    await session.write(
        AddItemPacket(
            item_id=body.item_id,
            coins=coins,
            room_id=_room_id(session, packet),
        )
    )


__all__ = ["add_item"]
