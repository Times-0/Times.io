"""Igloo-category (`g#`) package — furniture + floors/igloos/locations inventory.

Holds shared category body types and re-exports the public surface.
Per-opcode handlers register from sibling modules. Buy-floor / buy-igloo /
buy-location Pydantic bodies live local to those sibling modules.

Opcode discovery (clean-room; no GPL Timeline copy):
public Club Penguin Protocol wiki Standard Packets + MIT Houdini ``g#`` contracts.
Place/move/remove share ``g#ur`` (full layout replace); list is ``g#gf`` / ``g#gii``.
AS3 ``g#gii`` returns furniture + floors + igloos + locations slices.
"""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field

from timesio.protocol.handlers.igloo.router import igloo_router


class AddFurnitureBody(BaseModel):
    """``g#af`` args: furniture type id from the content catalog."""

    model_config = ConfigDict(frozen=True)

    furniture_type_id: int = Field(ge=1)


class GetIglooDetailsBody(BaseModel):
    """``g#gm`` args: owner penguin id."""

    model_config = ConfigDict(frozen=True)

    owner_id: int


# Handlers import bodies from this package; load them after bodies are defined.
from timesio.protocol.handlers.igloo.buy_floor import (  # noqa: E402
    AddFloorBody,
    add_floor,
)
from timesio.protocol.handlers.igloo.buy_igloo_type import (  # noqa: E402
    AddIglooTypeBody,
    add_igloo_type,
)
from timesio.protocol.handlers.igloo.buy_location import (  # noqa: E402
    AddLocationBody,
    add_location,
)
from timesio.protocol.handlers.igloo.details import get_igloo_details  # noqa: E402
from timesio.protocol.handlers.igloo.inventory import (  # noqa: E402
    add_furniture,
    get_furniture,
    get_igloo_inventory,
)
from timesio.protocol.handlers.igloo.layout import update_furniture  # noqa: E402

__all__ = [
    "AddFloorBody",
    "AddFurnitureBody",
    "AddIglooTypeBody",
    "AddLocationBody",
    "GetIglooDetailsBody",
    "add_floor",
    "add_furniture",
    "add_igloo_type",
    "add_location",
    "get_furniture",
    "get_igloo_details",
    "get_igloo_inventory",
    "igloo_router",
    "update_furniture",
]
