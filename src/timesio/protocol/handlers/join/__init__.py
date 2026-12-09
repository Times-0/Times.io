"""Join-category (`j#`) package — world/room/igloo join spine.

Holds shared category body types and re-exports the public surface.
Per-opcode handlers register from sibling modules.
"""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field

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


class JoinArcadeGameBody(BaseModel):
    """``j#jg`` args: arcade room external id (solo mini-game entry)."""

    model_config = ConfigDict(frozen=True)

    room_ext_id: int = Field(ge=1)


class JoinPlayerBody(BaseModel):
    """``j#jp`` args: player/igloo ref (+ optional AS3 place type).

    AS2 wire sends ``owner_id + 1000`` only; AS3 sends ``owner_id`` and
    ``igloo`` / ``backyard``. Capability decode lives in the adapter.
    """

    model_config = ConfigDict(frozen=True)

    player_ref: int
    place_type: str = Field(default="igloo")


# Handlers import bodies from this package; load them after bodies are defined.
from timesio.protocol.handlers.join.joined_igloo import get_joined_igloo  # noqa: E402
from timesio.protocol.handlers.join.player import join_player  # noqa: E402
from timesio.protocol.handlers.join.room import join_room  # noqa: E402
from timesio.protocol.handlers.join.server import join_server  # noqa: E402
from timesio.protocol.handlers.join.synced import get_room_synced  # noqa: E402

__all__ = [
    "JoinArcadeGameBody",
    "JoinPlayerBody",
    "JoinRoomBody",
    "JoinServerBody",
    "get_joined_igloo",
    "get_room_synced",
    "join_player",
    "join_room",
    "join_router",
    "join_server",
]
