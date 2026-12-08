"""Inventory-category (`i#`) package — list + buy clothing items.

Holds shared category body types and re-exports the public surface.
Per-opcode handlers register from sibling modules.

Opcode discovery (clean-room; no GPL Timeline copy):
public Club Penguin Protocol wiki Standard Packets + MIT Houdini ``i#gi`` / ``i#ai``.
"""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field

from timesio.protocol.handlers.inventory.router import inventory_router


class AddItemBody(BaseModel):
    """``i#ai`` args: clothing catalog item id."""

    model_config = ConfigDict(frozen=True)

    item_id: int = Field(ge=1)


# Handlers import bodies from this package; load them after bodies are defined.
from timesio.protocol.handlers.inventory.buy import add_item  # noqa: E402
from timesio.protocol.handlers.inventory.list_items import get_inventory  # noqa: E402

__all__ = [
    "AddItemBody",
    "add_item",
    "get_inventory",
    "inventory_router",
]
