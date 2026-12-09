"""Care-item inventory + delivery (`p#pgpi` / `papi` / `pcid`)."""

from __future__ import annotations

from timesio.domain.puffle import PuffleCareError, care_item
from timesio.domain.session import Session
from timesio.domain.world import WorldEngine
from timesio.enums import CoinLedgerReason, PuffleAction
from timesio.errors import InsufficientFundsError, WireError
from timesio.protocol.adapters.puffle import care_delivery_string
from timesio.protocol.codec import DecodedPacket
from timesio.protocol.handlers.puffle import CareItemIdBody, DeliverCareItemBody
from timesio.protocol.handlers.puffle.router import puffle_router
from timesio.protocol.packets import (
    AddPuffleCareItemPacket,
    CareItemDeliveredPacket,
    GetPuffleCareItemsPacket,
    GoldNuggetCurrenciesPacket,
    GoldOberryPacket,
    WireEncodable,
)


def _room_id(session: Session, packet: DecodedPacket) -> int:
    if packet.room_id is not None:
        return packet.room_id
    if session.player is not None and session.player.room_id is not None:
        return session.player.room_id
    return -1


async def _broadcast(
    engine: WorldEngine,
    session: Session,
    packet: WireEncodable,
) -> None:
    player = session.player
    if player is None:
        await session.write(packet)
        return
    room = engine.rooms.room_of(player.penguin_id)
    if room is None:
        await session.write(packet)
        return
    await engine.rooms.broadcast(room, packet)


@puffle_router.on(PuffleAction.GET_PUFFLE_CARE_ITEMS)
async def get_puffle_care_items(
    packet: DecodedPacket,
    session: Session,
    engine: WorldEngine,
) -> None:
    player = session.player
    if player is None or engine.puffles is None:
        return
    rows = await engine.puffles.list_care_items(player.penguin_id)
    await session.write(
        GetPuffleCareItemsPacket(
            items=tuple(f"{row.item_id}|{row.quantity}" for row in rows),
            room_id=_room_id(session, packet),
        )
    )


@puffle_router.on(PuffleAction.ADD_PUFFLE_CARE_ITEM)
async def add_puffle_care_item(
    body: CareItemIdBody,
    packet: DecodedPacket,
    session: Session,
    engine: WorldEngine,
) -> None:
    player = session.player
    if player is None or engine.puffles is None:
        return
    item = care_item(body.item_id)
    if item is None:
        await session.write(
            WireError.ITEM_NOT_FOUND.as_packet(room_id=_room_id(session, packet))
        )
        return

    coins = 0
    if engine.economy is not None and item.cost > 0:
        try:
            entry = await engine.economy.debit(
                player.penguin_id,
                item.cost,
                reason=CoinLedgerReason.PUFFLE_CARE_ITEM,
                push=False,
            )
        except InsufficientFundsError:
            await session.write(
                WireError.INSUFFICIENT_FUNDS.as_packet(
                    room_id=_room_id(session, packet)
                )
            )
            return
        coins = entry.balance_after
    elif engine.economy is not None:
        coins = await engine.economy.balance(player.penguin_id)

    try:
        owned = await engine.puffles.buy_care_item(player.penguin_id, body.item_id)
    except PuffleCareError as exc:
        wire = exc.wire or WireError.ITEM_NOT_FOUND
        await session.write(wire.as_packet(room_id=_room_id(session, packet)))
        return

    await session.write(
        AddPuffleCareItemPacket(
            item_id=owned.item_id,
            quantity=owned.quantity,
            coins=coins,
            room_id=_room_id(session, packet),
        )
    )


@puffle_router.on(PuffleAction.CARE_ITEM_DELIVERED)
async def care_item_delivered(
    body: DeliverCareItemBody,
    packet: DecodedPacket,
    session: Session,
    engine: WorldEngine,
) -> None:
    player = session.player
    if player is None or engine.puffles is None:
        return
    outcome = await engine.puffles.deliver_care_item(
        player.penguin_id,
        body.puffle_id,
        body.item_id,
    )
    if outcome is None:
        return
    room_id = _room_id(session, packet)
    await _broadcast(
        engine,
        session,
        CareItemDeliveredPacket(
            penguin_id=player.penguin_id,
            delivery=care_delivery_string(
                outcome.puffle,
                celebration=outcome.celebration,
            ),
            room_id=room_id,
        ),
    )
    if outcome.gold_oberry:
        walking_id = player.walking_puffle_id or outcome.puffle.puffle_id
        await _broadcast(
            engine,
            session,
            GoldOberryPacket(
                penguin_id=player.penguin_id,
                puffle_id=walking_id,
                room_id=room_id,
            ),
        )
        await session.write(
            GoldNuggetCurrenciesPacket(
                nuggets=engine.puffles.nugget_balance(player.penguin_id),
                room_id=room_id,
            )
        )


__all__ = [
    "add_puffle_care_item",
    "care_item_delivered",
    "get_puffle_care_items",
]
