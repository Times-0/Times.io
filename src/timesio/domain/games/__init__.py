"""Solo mini-game catalog stubs (room ext_id → definition).

Representative titles ship here; remaining arcade titles stay deferred
(see Project ``docs/deferred-pipeline.md``).
"""

from __future__ import annotations

from timesio.domain.game_session import MiniGameDefinition
from timesio.domain.games.cart_surfer import CART_SURFER
from timesio.domain.games.ice_fishing import ICE_FISHING

BUILTIN_MINI_GAMES: tuple[MiniGameDefinition, ...] = (
    CART_SURFER,
    ICE_FISHING,
)

__all__ = [
    "BUILTIN_MINI_GAMES",
    "CART_SURFER",
    "ICE_FISHING",
    "MiniGameDefinition",
]
