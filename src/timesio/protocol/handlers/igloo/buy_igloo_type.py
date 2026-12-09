"""Buy igloo type handler (`g#au`) — sibling module with local Pydantic body."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field

from timesio.domain.igloo_inventory import IglooInventoryError
from timesio.domain.session import Session
from timesio.domain.world import WorldEngine
from timesio.enums import CoinLedgerReason, IglooAction
from timesio.errors import InsufficientFundsError, WireError
from timesio.protocol.codec import DecodedPacket
from timesio.protocol.handlers.igloo.router import igloo_router
from timesio.protocol.packets import AddIglooTypePacket


class AddIglooTypeBody(BaseModel):
    """``g#au`` args: igloo type catalog id."""

    model_config = ConfigDict(frozen=True)

    igloo_type_id: int = Field(ge=1)


def _room_id(session: Session, packet: DecodedPacket) -> int:
    if packet.room_id is not None:
        return packet.room_id
    if session.player is not None and session.player.room_id is not None:
        return session.player.room_id
    return -1


@igloo_router.on(IglooAction.ADD_IGLOO_TYPE)
async def add_igloo_type(
    body: AddIglooTypeBody,
    packet: DecodedPacket,
    session: Session,
    engine: WorldEngine,
) -> None:
    """``g#au`` — buy an igloo type into owned inventory (AS3 ``g#gii`` igloos slice)."""
    player = session.player
    if player is None or engine.igloo_inventory is None:
        return

    crumb = engine.igloo_inventory.igloo_type(body.igloo_type_id)
    if crumb is None:
        await session.write(WireError.ITEM_NOT_FOUND.as_packet(room_id=_room_id(session, packet)))
        return

    coins = 0
    if engine.economy is not None and crumb.cost > 0:
        try:
            entry = await engine.economy.debit(
                player.penguin_id,
                crumb.cost,
                reason=CoinLedgerReason.IGLOO_TYPE_BUY,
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
        await engine.igloo_inventory.buy_igloo_type(player.penguin_id, body.igloo_type_id)
    except IglooInventoryError as exc:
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
        AddIglooTypePacket(
            igloo_type_id=body.igloo_type_id,
            coins=coins,
            room_id=_room_id(session, packet),
        )
    )


__all__ = ["AddIglooTypeBody", "add_igloo_type"]
