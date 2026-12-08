"""Setting-category (`s#`) package — clothing equip / unequip.

Holds shared category body types and re-exports the public surface.
Per-opcode handlers register from sibling modules.

Opcode discovery (clean-room; no GPL Timeline copy):
MIT Houdini ``s#upc``…``s#upp`` contracts. Unequip uses ``item_id=0``.
"""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field

from timesio.protocol.handlers.setting.router import setting_router


class EquipItemBody(BaseModel):
    """``s#up*`` args: clothing item id (``0`` unequips non-color slots)."""

    model_config = ConfigDict(frozen=True)

    item_id: int = Field(ge=0)


# Handlers import bodies from this package; load them after bodies are defined.
from timesio.protocol.handlers.setting.equip import (  # noqa: E402
    update_body,
    update_color,
    update_face,
    update_feet,
    update_flag,
    update_hand,
    update_head,
    update_neck,
    update_photo,
)

__all__ = [
    "EquipItemBody",
    "setting_router",
    "update_body",
    "update_color",
    "update_face",
    "update_feet",
    "update_flag",
    "update_hand",
    "update_head",
    "update_neck",
    "update_photo",
]
