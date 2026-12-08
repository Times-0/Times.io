"""Join-category (`j#`) package — world/room join spine.

Holds shared category body types and re-exports the public surface.
Per-opcode handlers register from sibling modules.
"""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict

from timesio.protocol.handlers.join.router import join_router


class JoinServerBody(BaseModel):
    """``j#js`` args: penguin id + confirm token."""

    model_config = ConfigDict(frozen=True)

    penguin_id: int = 1
    confirm_token: str = ""


class JoinRoomBody(BaseModel):
    """``j#jr`` args: x, y, room external id."""

    model_config = ConfigDict(frozen=True)

    x: int = 0
    y: int = 0
    ext_id: int


# Handlers import bodies from this package; load them after bodies are defined.
from timesio.protocol.handlers.join.room import join_room  # noqa: E402
from timesio.protocol.handlers.join.server import join_server  # noqa: E402

__all__ = [
    "JoinRoomBody",
    "JoinServerBody",
    "join_room",
    "join_router",
    "join_server",
]
