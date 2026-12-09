"""EPF mission entry stubs — System Defender + Spy Drills (beyond spy-phone).

Clean-room: MIT Houdini ``f#epfgrantreward`` / ``z#zr`` / ``z#zc`` / ``z#epfsf``
contracts + public Club Penguin Wiki System Defender / Spy Drills surfaces.
Full tower-defense / drill engines and PSA mission SWF progress stay deferred.
"""

from __future__ import annotations

import random
from dataclasses import dataclass

from timesio.enums import SystemDefenderLevel

SYSTEM_DEFENDER_REWARD_CAP = 45
SPY_DRILL_REWARD_CAP = 6
SPY_DRILL_POOL_SIZE = 10
SPY_DRILL_OFFER_COUNT = 3
SPY_DRILL_DIFFICULTY_MIN = 1
SPY_DRILL_DIFFICULTY_MAX = 6

SYSTEM_DEFENDER_LEVELS: tuple[SystemDefenderLevel, ...] = tuple(SystemDefenderLevel)


@dataclass(frozen=True, slots=True)
class SystemDefenderDefinition:
    """Typed System Defender campaign stub (Command Room overlay)."""

    key: str
    name: str
    levels: tuple[SystemDefenderLevel, ...] = SYSTEM_DEFENDER_LEVELS
    reward_medal_cap: int = SYSTEM_DEFENDER_REWARD_CAP


SYSTEM_DEFENDER = SystemDefenderDefinition(
    key="system_defender",
    name="System Defender",
)


@dataclass(frozen=True, slots=True)
class SpyDrillsDefinition:
    """Typed Spy Drills entry stub (agent-only Command Room drills)."""

    key: str
    name: str
    pool_size: int = SPY_DRILL_POOL_SIZE
    offer_count: int = SPY_DRILL_OFFER_COUNT
    difficulty_min: int = SPY_DRILL_DIFFICULTY_MIN
    difficulty_max: int = SPY_DRILL_DIFFICULTY_MAX
    reward_medal_cap: int = SPY_DRILL_REWARD_CAP


SPY_DRILLS = SpyDrillsDefinition(
    key="spy_drills",
    name="Spy Drills",
)


@dataclass(frozen=True, slots=True)
class SpyDrillsOffer:
    """One Spy Drills lobby offer: three drill ids + difficulty."""

    drill_ids: tuple[int, int, int]
    difficulty: int

    def drills_token(self) -> str:
        """Wire token ``id,id,id`` for ``zr``."""
        return ",".join(str(drill_id) for drill_id in self.drill_ids)


def offer_spy_drills(
    *,
    rng: random.Random | None = None,
    definition: SpyDrillsDefinition = SPY_DRILLS,
) -> SpyDrillsOffer:
    """Pick three distinct drills from ``1..pool_size`` and a difficulty."""
    picker = rng if rng is not None else random.Random()
    pool = list(range(1, definition.pool_size + 1))
    if definition.offer_count > len(pool):
        raise ValueError("spy drill offer_count exceeds pool_size")
    picked = tuple(
        picker.sample(pool, definition.offer_count),
    )
    difficulty = picker.randint(definition.difficulty_min, definition.difficulty_max)
    return SpyDrillsOffer(
        drill_ids=(picked[0], picked[1], picked[2]),
        difficulty=difficulty,
    )


def clamp_reward_medals(requested: int, *, cap: int) -> int:
    """Non-negative medal grant capped at ``cap`` (Houdini System Defender / drills)."""
    return max(0, min(int(cap), int(requested)))


__all__ = [
    "SPY_DRILLS",
    "SPY_DRILL_DIFFICULTY_MAX",
    "SPY_DRILL_DIFFICULTY_MIN",
    "SPY_DRILL_OFFER_COUNT",
    "SPY_DRILL_POOL_SIZE",
    "SPY_DRILL_REWARD_CAP",
    "SYSTEM_DEFENDER",
    "SYSTEM_DEFENDER_LEVELS",
    "SYSTEM_DEFENDER_REWARD_CAP",
    "SpyDrillsDefinition",
    "SpyDrillsOffer",
    "SystemDefenderDefinition",
    "clamp_reward_medals",
    "offer_spy_drills",
]
