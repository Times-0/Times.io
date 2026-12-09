"""Solo mini-game catalog stubs (room ext_id → definition).

Representative titles ship here; remaining arcade titles stay deferred
(see Project ``docs/deferred-pipeline.md`` / repo ``docs/deferred-pipeline.md``).
"""

from __future__ import annotations

from timesio.domain.game_session import MiniGameDefinition
from timesio.domain.games.bean_counters import BEAN_COUNTERS
from timesio.domain.games.cart_surfer import CART_SURFER
from timesio.domain.games.hydro_hopper import HYDRO_HOPPER
from timesio.domain.games.ice_fishing import ICE_FISHING
from timesio.domain.games.puffle_roundup import PUFFLE_ROUNDUP

BUILTIN_MINI_GAMES: tuple[MiniGameDefinition, ...] = (
    BEAN_COUNTERS,
    PUFFLE_ROUNDUP,
    HYDRO_HOPPER,
    ICE_FISHING,
    CART_SURFER,
)

__all__ = [
    "BEAN_COUNTERS",
    "BUILTIN_MINI_GAMES",
    "CART_SURFER",
    "HYDRO_HOPPER",
    "ICE_FISHING",
    "MiniGameDefinition",
    "PUFFLE_ROUNDUP",
]
