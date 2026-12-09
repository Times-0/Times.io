"""Igloo furniture inventory handlers (`g#gf` / ``g#gii`` / ``g#af``)."""

from __future__ import annotations

from timesio.domain.furniture import FurnitureError
from timesio.domain.session import Session
from timesio.domain.world import WorldEngine
from timesio.enums import CoinLedgerReason, IglooAction
from timesio.errors import InsufficientFundsError, WireError
from timesio.protocol.adapters.furniture import (
    as3_furniture_inventory_string,
    as3_owned_asset_inventory_string,
    owned_furniture_string,
)
from timesio.protocol.codec import DecodedPacket
from timesio.protocol.handlers.igloo import AddFurnitureBody
from timesio.protocol.handlers.igloo.router import igloo_router
from timesio.protocol.packets import (
    AddFurniturePacket,
    GetFurniturePacket,
    GetIglooInventoryPacket,
)


def _room_id(session: Session, packet: DecodedPacket) -> int:
    if packet.room_id is not None:
        return packet.room_id
    if session.player is not None and session.player.room_id is not None:
        return session.player.room_id
    return -1


@igloo_router.on(IglooAction.GET_FURNITURE)
async def get_furniture(
    packet: DecodedPacket,
    session: Session,
    engine: WorldEngine,
) -> None:
    """``g#gf`` — list owned furniture inventory (AS2)."""
    player = session.player
    if player is None or engine.furniture is None:
        return
    rows = await engine.furniture.list_owned(player.penguin_id)
    await session.write(
        GetFurniturePacket(
            furniture=owned_furniture_string(rows),
            room_id=_room_id(session, packet),
        )
    )


@igloo_router.on(IglooAction.GET_IGLOO_INVENTORY)
async def get_igloo_inventory(
    packet: DecodedPacket,
    session: Session,
    engine: WorldEngine,
) -> None:
    """``g#gii`` — AS3 igloo inventory (furniture + floors + igloos + locations)."""
    player = session.player
    if player is None or engine.furniture is None:
        return
    rows = await engine.furniture.list_owned(player.penguin_id)
    floors = ""
    igloos = ""
    locations = ""
    if engine.igloo_inventory is not None:
        floors = as3_owned_asset_inventory_string(
            await engine.igloo_inventory.list_floors(player.penguin_id)
        )
        igloos = as3_owned_asset_inventory_string(
            await engine.igloo_inventory.list_igloo_types(player.penguin_id)
        )
        locations = as3_owned_asset_inventory_string(
            await engine.igloo_inventory.list_locations(player.penguin_id)
        )
    await session.write(
        GetIglooInventoryPacket(
            furniture=as3_furniture_inventory_string(rows),
            floors=floors,
            igloos=igloos,
            locations=locations,
            room_id=_room_id(session, packet),
        )
    )


@igloo_router.on(IglooAction.ADD_FURNITURE)
async def add_furniture(
    body: AddFurnitureBody,
    packet: DecodedPacket,
    session: Session,
    engine: WorldEngine,
) -> None:
    """``g#af`` — buy furniture from the content catalog."""
    player = session.player
    if player is None or engine.furniture is None:
        return

    crumb = engine.furniture.furniture_type(body.furniture_type_id)
    if crumb is None:
        await session.write(WireError.ITEM_NOT_FOUND.as_packet(room_id=_room_id(session, packet)))
        return

    coins = 0
    if engine.economy is not None and crumb.cost > 0:
        try:
            entry = await engine.economy.debit(
                player.penguin_id,
                crumb.cost,
                reason=CoinLedgerReason.FURNITURE_BUY,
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
        await engine.furniture.buy(player.penguin_id, body.furniture_type_id)
    except FurnitureError as exc:
        if engine.economy is not None and crumb.cost > 0:
            await engine.economy.credit(
                player.penguin_id,
                crumb.cost,
                reason=CoinLedgerReason.REFUND,
                push=False,
            )
        await session.write(exc.wire.as_packet(room_id=_room_id(session, packet)))
        return

    await session.write(
        AddFurniturePacket(
            furniture_type_id=body.furniture_type_id,
            coins=coins,
            room_id=_room_id(session, packet),
        )
    )


__all__ = ["add_furniture", "get_furniture", "get_igloo_inventory"]
