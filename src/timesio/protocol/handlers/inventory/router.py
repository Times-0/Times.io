"""Inventory-category PacketRouter (`i#`)."""

from __future__ import annotations

from timesio.enums import ConnectionPhase, XtCategory
from timesio.protocol.router import PacketRouter

inventory_router = PacketRouter(
    prefix=XtCategory.INVENTORY,
    phases=(ConnectionPhase.WORLD,),
)

__all__ = ["inventory_router"]
