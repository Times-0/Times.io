"""Solo mini-game catalog stubs (room ext_id → definition).

Representative titles ship here; remaining arcade titles stay deferred
(see Project ``docs/deferred-pipeline.md`` / repo ``docs/deferred-pipeline.md``).
"""

from __future__ import annotations

from timesio.domain.game_session import MiniGameDefinition
from timesio.domain.games.aqua_grabber import (
    AQUA_GRABBER,
    AQUA_GRABBER_RULES,
    AquaGrabberRules,
)
from timesio.domain.games.bean_counters import (
    BEAN_COUNTERS,
    BEAN_COUNTERS_RULES,
    BeanCountersRules,
)
from timesio.domain.games.bits_and_bolts import BITS_AND_BOLTS
from timesio.domain.games.cart_surfer import (
    CART_SURFER,
    CART_SURFER_RULES,
    CartSurferRules,
)
from timesio.domain.games.catchin_waves import (
    CATCHIN_WAVES,
    CATCHIN_WAVES_RULES,
    CatchinWavesRules,
)
from timesio.domain.games.dance_contest import DANCE_CONTEST
from timesio.domain.games.dj3k import DJ3K
from timesio.domain.games.hydro_hopper import (
    HYDRO_HOPPER,
    HYDRO_HOPPER_RULES,
    HydroHopperRules,
)
from timesio.domain.games.ice_fishing import (
    ICE_FISHING,
    ICE_FISHING_RULES,
    IceFishingRules,
)
from timesio.domain.games.jet_pack import (
    JET_PACK,
    JET_PACK_RULES,
    JetPackRules,
)
from timesio.domain.games.paint_by_letters import (
    PAINT_BY_LETTERS,
    PAINT_BY_LETTERS_BOOK2,
    PAINT_BY_LETTERS_BOOK2_RULES,
    PAINT_BY_LETTERS_BOOK3,
    PAINT_BY_LETTERS_BOOK3_RULES,
    PAINT_BY_LETTERS_RULES,
    PaintByLettersRules,
)
from timesio.domain.games.pizzatron import (
    PIZZATRON,
    PIZZATRON_RULES,
    PizzatronRules,
)
from timesio.domain.games.puffle_launch import PUFFLE_LAUNCH
from timesio.domain.games.puffle_roundup import (
    PUFFLE_ROUNDUP,
    PUFFLE_ROUNDUP_RULES,
    PuffleRoundUpRules,
)
from timesio.domain.games.pufflescape import PUFFLESCAPE
from timesio.domain.games.smoothie_smash import SMOOTHIE_SMASH
from timesio.domain.games.system_defender import SYSTEM_DEFENDER_ARCADE
from timesio.domain.games.thin_ice import (
    THIN_ICE,
    THIN_ICE_RULES,
    ThinIceRules,
)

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
    PAINT_BY_LETTERS,
    PAINT_BY_LETTERS_BOOK2,
    PAINT_BY_LETTERS_BOOK3,
    DJ3K,
    PUFFLE_LAUNCH,
    SMOOTHIE_SMASH,
    BITS_AND_BOLTS,
    PUFFLESCAPE,
    DANCE_CONTEST,
    SYSTEM_DEFENDER_ARCADE,
)

__all__ = [
    "AQUA_GRABBER",
    "AQUA_GRABBER_RULES",
    "AquaGrabberRules",
    "BEAN_COUNTERS",
    "BEAN_COUNTERS_RULES",
    "BITS_AND_BOLTS",
    "BUILTIN_MINI_GAMES",
    "BeanCountersRules",
    "CART_SURFER",
    "CART_SURFER_RULES",
    "CATCHIN_WAVES",
    "CATCHIN_WAVES_RULES",
    "CartSurferRules",
    "CatchinWavesRules",
    "DANCE_CONTEST",
    "DJ3K",
    "HYDRO_HOPPER",
    "HYDRO_HOPPER_RULES",
    "HydroHopperRules",
    "ICE_FISHING",
    "ICE_FISHING_RULES",
    "IceFishingRules",
    "JET_PACK",
    "JET_PACK_RULES",
    "JetPackRules",
    "MiniGameDefinition",
    "PAINT_BY_LETTERS",
    "PAINT_BY_LETTERS_BOOK2",
    "PAINT_BY_LETTERS_BOOK2_RULES",
    "PAINT_BY_LETTERS_BOOK3",
    "PAINT_BY_LETTERS_BOOK3_RULES",
    "PAINT_BY_LETTERS_RULES",
    "PIZZATRON",
    "PIZZATRON_RULES",
    "PUFFLE_LAUNCH",
    "PUFFLE_ROUNDUP",
    "PUFFLE_ROUNDUP_RULES",
    "PUFFLESCAPE",
    "PaintByLettersRules",
    "PizzatronRules",
    "PuffleRoundUpRules",
    "SMOOTHIE_SMASH",
    "SYSTEM_DEFENDER_ARCADE",
    "THIN_ICE",
    "THIN_ICE_RULES",
    "ThinIceRules",
]
