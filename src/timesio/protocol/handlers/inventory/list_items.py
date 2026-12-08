"""Inventory list handler (`i#gi`)."""

from __future__ import annotations

from timesio.domain.session import Session
from timesio.domain.world import WorldEngine
from timesio.enums import InventoryAction
from timesio.protocol.adapters.inventory import inventory_item_ids
from timesio.protocol.codec import DecodedPacket
from timesio.protocol.handlers.inventory.router import inventory_router
from timesio.protocol.packets import GetInventoryPacket


def _room_id(session: Session, packet: DecodedPacket) -> int:
    if packet.room_id is not None:
        return packet.room_id
    if session.player is not None and session.player.room_id is not None:
        return session.player.room_id
    return -1


@inventory_router.on(InventoryAction.GET_INVENTORY)
async def get_inventory(
    packet: DecodedPacket,
    session: Session,
    engine: WorldEngine,
) -> None:
    """``i#gi`` — list owned clothing inventory (AS2 + AS3)."""
    player = session.player
    if player is None or engine.inventory is None:
        return
    owned = await engine.inventory.list_owned(player.penguin_id)
    # Keep hot runtime inventory in sync with SoR list.
    player.inventory = set(owned)
    await session.write(
        GetInventoryPacket(
            item_ids=inventory_item_ids(owned),
            room_id=_room_id(session, packet),
        )
    )


__all__ = ["get_inventory"]
