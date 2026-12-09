"""Solo mini-game XT stubs — shared session + representative titles.

Category package: shared enter / score / leave surface with sibling modules
per representative game (Cart Surfer, Ice Fishing). Wire spans ``j#jg`` and
``z#zo`` / ``z#lz`` (handlers register onto join + waddle routers).

Opcode discovery (clean-room; no GPL Timeline copy):
- Club Penguin Protocol wiki Standard Packets ``j#jg`` (Join Game)
- MIT Houdini ``houdini/handlers/games/__init__.py`` ``XTPacket('zo', ext='z')``
- Leave-game ``z#lz`` from Times.io behavior inventory (restore previous place)

Deferred arcade titles are listed in Project ``docs/deferred-pipeline.md``.
"""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict

from timesio.protocol.handlers.join import JoinArcadeGameBody


class GameOverBody(BaseModel):
    """``z#zo`` args: client-reported score for solo settle."""

    model_config = ConfigDict(frozen=True)

    score: int


# Handlers + sibling title modules register after shared bodies exist.
from timesio.protocol.handlers.game import cart_surfer as cart_surfer  # noqa: E402
from timesio.protocol.handlers.game import ice_fishing as ice_fishing  # noqa: E402
from timesio.protocol.handlers.game.session import (  # noqa: E402
    game_over,
    join_arcade_game,
    leave_arcade_game,
)

__all__ = [
    "GameOverBody",
    "JoinArcadeGameBody",
    "cart_surfer",
    "game_over",
    "ice_fishing",
    "join_arcade_game",
    "leave_arcade_game",
]
