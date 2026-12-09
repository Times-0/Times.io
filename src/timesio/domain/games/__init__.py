"""Solo mini-game catalog stubs (room ext_id → definition).

Representative titles ship here; remaining arcade titles stay deferred
(see Project ``docs/deferred-pipeline.md`` / repo ``docs/deferred-pipeline.md``).
"""

from __future__ import annotations

from timesio.domain.game_session import MiniGameDefinition
from timesio.domain.games.aqua_grabber import AQUA_GRABBER
from timesio.domain.games.bean_counters import BEAN_COUNTERS
from timesio.domain.games.cart_surfer import CART_SURFER
from timesio.domain.games.catchin_waves import CATCHIN_WAVES
from timesio.domain.games.hydro_hopper import HYDRO_HOPPER
from timesio.domain.games.ice_fishing import ICE_FISHING
from timesio.domain.games.jet_pack import JET_PACK
from timesio.domain.games.pizzatron import PIZZATRON
from timesio.domain.games.puffle_roundup import PUFFLE_ROUNDUP
from timesio.domain.games.thin_ice import THIN_ICE

BUILTIN_MINI_GAMES: tuple[MiniGameDefinition, ...] = (
    BEAN_COUNTERS,
    PUFFLE_ROUNDUP,
    HYDRO_HOPPER,
    ICE_FISHING,
    CART_SURFER,
    JET_PACK,
    THIN_ICE,
    PIZZATRON,
    CATCHIN_WAVES,
    AQUA_GRABBER,
)

__all__ = [
    "AQUA_GRABBER",
    "BEAN_COUNTERS",
    "BUILTIN_MINI_GAMES",
    "CART_SURFER",
    "CATCHIN_WAVES",
    "HYDRO_HOPPER",
    "ICE_FISHING",
    "JET_PACK",
    "MiniGameDefinition",
    "PIZZATRON",
    "PUFFLE_ROUNDUP",
    "THIN_ICE",
]
