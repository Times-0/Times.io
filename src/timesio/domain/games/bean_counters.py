"""Bean Counters (room 901) — solo score / rules / stamps surface.

Clean-room (Apache-2.0): Club Penguin wiki gameplay + scoring primary; MIT
Houdini ``default_score_games`` / ``zo`` stamp end-screen secondary. No GPL
Timeline source.

Classic Disney Club Penguin listed Bean Counters as **no stamps**. Remake
stamp *kinds* are documented for catalog binding; the default title ships with
an empty ``stamp_ids`` group and still emits Houdini-shaped ``zo`` stamp
fields (empty recent / zero group totals).
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field

from timesio.domain.game_session import MiniGameDefinition, ScoreCreditMode
from timesio.domain.match import DEFAULT_MAX_SETTLE_COINS, DEFAULT_SCORE_COIN_DIVISOR
from timesio.enums import (
    BeanCountersMode,
    BeanCountersStampKind,
    MatchFailureKind,
    SoloGameRulesKey,
)
from timesio.errors import MatchError
from timesio.protocol.adapters.stamp import stamps_pipe_string

BEAN_COUNTERS_ROOM_EXT_ID = 901
BEAN_COUNTERS_POINTS_PER_BAG = 5
BEAN_COUNTERS_LEVEL_COUNT = 5
BEAN_COUNTERS_LEVEL_1_BAG_TARGET = 20  # wiki: 20 bags → 100 points
BEAN_COUNTERS_MAX_CARRY = 5
BEAN_COUNTERS_STARTING_LIVES = 3
BEAN_COUNTERS_EXTRA_LIFE_LEVELS: tuple[int, ...] = (3, 5)
BEAN_COUNTERS_COMPLETION_COIN_BONUS = 60
BEAN_COUNTERS_BAG_SECRET_COINS_PER_BAG = 50
# Soft anti-cheat ceiling for client-reported score (Jellybean extreme can run high).
BEAN_COUNTERS_MAX_CLIENT_SCORE = 500_000


class BeanCountersObstacle(StrEnum):
    """Flying hazards by level unlock (wiki landing lanes)."""

    ANVIL = "anvil"  # from level 2 — lands by the truck
    FISH = "fish"  # from level 3 — lands by the dock
    FLOWER_POT = "flower_pot"  # from level 4 — lands mid-lane


@dataclass(frozen=True, slots=True)
class BeanCountersRunSummary:
    """Server-side reconstruction helpers for wiki scoring (not inbound XT)."""

    bags_loaded: int = 0
    levels_completed: int = 0
    lives_remaining: int = BEAN_COUNTERS_STARTING_LIVES
    bag_secret_bags: int = 0
    completed: bool = False
    mode: BeanCountersMode = BeanCountersMode.NORMAL
    level_without_drop: bool = False
    found_jellybean: bool = False


class GameEndStampInfo(BaseModel):
    """Houdini ``zo`` stamp end-screen fields after coins.

    Wire: ``%xt%zo%<room>%<coins>%<recent>%<owned_in_group>%<group_total>%<owned_all>%``
    """

    model_config = ConfigDict(frozen=True)

    recent_stamp_ids: str = ""
    stamps_collected: int = Field(default=0, ge=0)
    stamps_total: int = Field(default=0, ge=0)
    total_stamps: int = Field(default=0, ge=0)

    def as_parts(self) -> tuple[str, int, int, int]:
        return (
            self.recent_stamp_ids,
            self.stamps_collected,
            self.stamps_total,
            self.total_stamps,
        )


@dataclass(frozen=True, slots=True)
class BeanCountersSettle:
    """Coins after score credit (+ optional all-stamps double) and stamp fields."""

    score: int
    coins: int
    doubled: bool
    stamp_info: GameEndStampInfo


@dataclass(frozen=True, slots=True)
class BeanCountersRules:
    """Authoritative Bean Counters scoring + stamp end-screen surface."""

    rules_key: SoloGameRulesKey = SoloGameRulesKey.BEAN_COUNTERS
    room_ext_id: int = BEAN_COUNTERS_ROOM_EXT_ID
    points_per_bag: int = BEAN_COUNTERS_POINTS_PER_BAG
    level_count: int = BEAN_COUNTERS_LEVEL_COUNT
    level_1_bag_target: int = BEAN_COUNTERS_LEVEL_1_BAG_TARGET
    max_carry: int = BEAN_COUNTERS_MAX_CARRY
    starting_lives: int = BEAN_COUNTERS_STARTING_LIVES
    extra_life_levels: tuple[int, ...] = BEAN_COUNTERS_EXTRA_LIFE_LEVELS
    completion_coin_bonus: int = BEAN_COUNTERS_COMPLETION_COIN_BONUS
    bag_secret_coins_per_bag: int = BEAN_COUNTERS_BAG_SECRET_COINS_PER_BAG
    score_divisor: int = DEFAULT_SCORE_COIN_DIVISOR
    max_client_score: int = BEAN_COUNTERS_MAX_CLIENT_SCORE
    max_coins: int = DEFAULT_MAX_SETTLE_COINS
    # Classic Disney CP: empty. Remake catalogs may bind positive ids.
    stamp_ids: tuple[int, ...] = ()
    stamp_kind_ids: Mapping[BeanCountersStampKind, int] | None = None

    def level_1_points(self) -> int:
        return self.level_1_bag_target * self.points_per_bag

    def obstacles_for_level(self, level: int) -> frozenset[BeanCountersObstacle]:
        if level < 1 or level > self.level_count:
            raise ValueError(f"Bean Counters level must be 1–{self.level_count}")
        hazards: set[BeanCountersObstacle] = set()
        if level >= 2:
            hazards.add(BeanCountersObstacle.ANVIL)
        if level >= 3:
            hazards.add(BeanCountersObstacle.FISH)
        if level >= 4:
            hazards.add(BeanCountersObstacle.FLOWER_POT)
        return frozenset(hazards)

    def client_score_for_run(self, run: BeanCountersRunSummary) -> int:
        """Compose the client-reported score that maps through ÷10 → coins.

        Wiki coin bonuses (completion / bag secret) are encoded as
        ``coins * divisor`` so Houdini-style ``score // 10`` (Times.io round)
        yields the documented coin amounts.
        """
        if run.bags_loaded < 0 or run.bag_secret_bags < 0:
            raise MatchError(MatchFailureKind.SCORE_REJECTED)
        score = int(run.bags_loaded) * self.points_per_bag
        if run.completed:
            score += self.completion_coin_bonus * self.score_divisor
        score += int(run.bag_secret_bags) * self.bag_secret_coins_per_bag * self.score_divisor
        return score

    def stamp_kinds_for_run(self, run: BeanCountersRunSummary) -> frozenset[BeanCountersStampKind]:
        """Wiki remake stamp kinds implied by a reconstructed run (not inbound XT)."""
        kinds: set[BeanCountersStampKind] = set()
        if run.found_jellybean or run.mode is not BeanCountersMode.NORMAL:
            kinds.add(BeanCountersStampKind.JELLYBEANS)
        if run.completed and run.mode is BeanCountersMode.NORMAL:
            kinds.add(BeanCountersStampKind.COFFEE_MAKER)
        if run.completed and run.lives_remaining >= 5:
            kinds.add(BeanCountersStampKind.PERFECT_EMPLOYEE)
        if run.level_without_drop and run.levels_completed >= 1:
            kinds.add(BeanCountersStampKind.FLOOR_IS_JAVA)
        if run.completed and run.mode is BeanCountersMode.JELLYBEAN_HARD:
            kinds.add(BeanCountersStampKind.JELLYBEAN_ENTHUSIAST)
        if run.completed and run.mode is BeanCountersMode.JELLYBEAN_EXPERT:
            kinds.add(BeanCountersStampKind.JELLYBEAN_PROFESSIONAL)
        if run.completed and run.mode is BeanCountersMode.JELLYBEAN_EXTREME:
            kinds.add(BeanCountersStampKind.TERTIARY_JELLYBEAN)
        return frozenset(kinds)

    def stamp_ids_for_kinds(
        self,
        kinds: Sequence[BeanCountersStampKind] | frozenset[BeanCountersStampKind],
    ) -> tuple[int, ...]:
        mapping = self.stamp_kind_ids or {}
        return tuple(
            sorted({mapping[kind] for kind in kinds if kind in mapping})
        )

    def coins_for_score(self, score: int) -> int:
        """Map client score → coins (shared solo ÷10 path; rejects over cap)."""
        if score < 0 or score > self.max_client_score:
            raise MatchError(MatchFailureKind.SCORE_REJECTED)
        coins = int(round(score / self.score_divisor))
        if coins > self.max_coins:
            raise MatchError(MatchFailureKind.SCORE_REJECTED)
        return coins

    def all_stamps_owned(self, owned_stamp_ids: Sequence[int]) -> bool:
        if not self.stamp_ids:
            return False
        owned = set(owned_stamp_ids)
        return all(stamp_id in owned for stamp_id in self.stamp_ids)

    def game_end_stamp_info(
        self,
        *,
        owned_stamp_ids: Sequence[int],
        recent_stamp_ids: Sequence[int],
        total_stamps: int | None = None,
    ) -> GameEndStampInfo:
        group = set(self.stamp_ids)
        owned_in_group = sorted(stamp_id for stamp_id in owned_stamp_ids if stamp_id in group)
        recent_in_group = [
            stamp_id for stamp_id in recent_stamp_ids if stamp_id in group
        ]
        owned_all = (
            int(total_stamps)
            if total_stamps is not None
            else len(owned_stamp_ids)
        )
        return GameEndStampInfo(
            recent_stamp_ids=stamps_pipe_string(recent_in_group),
            stamps_collected=len(owned_in_group),
            stamps_total=len(self.stamp_ids),
            total_stamps=max(0, owned_all),
        )

    def settle(
        self,
        score: int,
        *,
        owned_stamp_ids: Sequence[int] = (),
        recent_stamp_ids: Sequence[int] = (),
        total_stamps: int | None = None,
    ) -> BeanCountersSettle:
        coins = self.coins_for_score(score)
        doubled = self.all_stamps_owned(owned_stamp_ids)
        if doubled:
            coins *= 2
            if coins > self.max_coins:
                raise MatchError(MatchFailureKind.SCORE_REJECTED)
        stamp_info = self.game_end_stamp_info(
            owned_stamp_ids=owned_stamp_ids,
            recent_stamp_ids=recent_stamp_ids,
            total_stamps=total_stamps,
        )
        return BeanCountersSettle(
            score=score,
            coins=coins,
            doubled=doubled,
            stamp_info=stamp_info,
        )


BEAN_COUNTERS_RULES = BeanCountersRules()

BEAN_COUNTERS = MiniGameDefinition(
    key="beans",
    name="Bean Counters",
    room_ext_id=BEAN_COUNTERS_ROOM_EXT_ID,
    score_mode=ScoreCreditMode.DIVIDE_BY_TEN,
    rules_key=SoloGameRulesKey.BEAN_COUNTERS.value,
    stamp_ids=(),
)

__all__ = [
    "BEAN_COUNTERS",
    "BEAN_COUNTERS_BAG_SECRET_COINS_PER_BAG",
    "BEAN_COUNTERS_COMPLETION_COIN_BONUS",
    "BEAN_COUNTERS_EXTRA_LIFE_LEVELS",
    "BEAN_COUNTERS_LEVEL_1_BAG_TARGET",
    "BEAN_COUNTERS_LEVEL_COUNT",
    "BEAN_COUNTERS_MAX_CARRY",
    "BEAN_COUNTERS_MAX_CLIENT_SCORE",
    "BEAN_COUNTERS_POINTS_PER_BAG",
    "BEAN_COUNTERS_ROOM_EXT_ID",
    "BEAN_COUNTERS_RULES",
    "BEAN_COUNTERS_STARTING_LIVES",
    "BeanCountersObstacle",
    "BeanCountersRules",
    "BeanCountersRunSummary",
    "BeanCountersSettle",
    "GameEndStampInfo",
]
