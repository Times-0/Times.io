"""Player-transform category (`pt#`) — avatar sprite transformation.

Shared category body types live here; per-opcode handlers stay in sibling modules.

Opcode discovery (clean-room; no GPL Timeline copy):
MIT Houdini ``XTPacket('pt', 'spts')`` — set player avatar / transformation sprite.
Outbound room notify is single-form ``spts``. AS2 and AS3 share the opcode.
"""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field

from timesio.protocol.handlers.transform.router import transform_router


class SetPlayerTransformationBody(BaseModel):
    """``pt#spts`` args: avatar / transformation sprite id (``0`` = default)."""

    model_config = ConfigDict(frozen=True)

    avatar_id: int = Field(ge=0)


# Handlers import bodies from this package; load them after bodies are defined.
from timesio.protocol.handlers.transform.set_transform import (  # noqa: E402
    set_player_transformation,
)

__all__ = [
    "SetPlayerTransformationBody",
    "set_player_transformation",
    "transform_router",
]
