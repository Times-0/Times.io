"""Waddle match-entry (`w#`) package — join game from lobby / matchmaking.

Holds shared category body types and re-exports the public surface.
Per-opcode handlers register from sibling modules.

Opcode discovery (clean-room; no GPL Timeline copy):
MIT Houdini ``XTPacket('w', 'jx')`` — AS2 and AS3 share the opcode.
Seat join / leave / get remain ``z#jw`` / ``lw`` / ``gw``; table ``a#`` deferred.
"""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field

from timesio.protocol.handlers.waddle_game.router import waddle_game_router


class JoinGameBody(BaseModel):
    """``w#jx`` args: host room ext id + waddle id to enter."""

    model_config = ConfigDict(frozen=True)

    room_ext_id: int = Field(ge=1)
    waddle_id: int = Field(ge=1)


# Handlers import bodies from this package; load them after bodies are defined.
from timesio.protocol.handlers.waddle_game.join_game import join_game  # noqa: E402

__all__ = [
    "JoinGameBody",
    "join_game",
    "waddle_game_router",
]
