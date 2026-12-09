"""Pizzatron 3000 (room 910) — solo score / rules / stamps surface.

Clean-room (Apache-2.0): Timeline solo ``zo`` settle + Club Penguin wiki
gameplay/scoring as primary (wiki verifies Timeline); MIT Houdini ``zo`` stamp
end-screen field shape secondary. No GPL Timeline source copied.

Timeline ``handleGameOver`` credits ``round(score / 10)`` for solo ``Game``
rooms (including 910) and doubles when the room stamp group is complete.
Timeline crumbs bind Pizzatron 3000 ``stamp_group_id`` **54** (Disney ids
392–410 even). Houdini typically leaves 910 off ``default_score_games``
(÷10 path) — Times.io follows **Timeline** primary (``round(score/10)``).
Shared arcade session spine keeps the end-screen until ``z#lz``; ``zo`` stamp
fields use :class:`GameEndStampInfo`.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from types import MappingProxyType

from timesio.domain.game_session import MiniGameDefinition, ScoreCreditMode
from timesio.domain.games.end_stamp import GameEndStampInfo
from timesio.domain.match import DEFAULT_MAX_SETTLE_COINS, DEFAULT_SCORE_COIN_DIVISOR
from timesio.enums import (
    MatchFailureKind,
    PizzatronMode,
    PizzatronOrderKind,
    PizzatronStampKind,
    SoloGameRulesKey,
)
from timesio.errors import MatchError
from timesio.protocol.adapters.stamp import stamps_pipe_string

PIZZATRON_ROOM_EXT_ID = 910
PIZZATRON_STAMP_GROUP_ID = 54
PIZZATRON_MAX_CORRECT = 40
PIZZATRON_MAX_MISTAKES = 5
PIZZATRON_NORMAL_COINS_PER_PIZZA = 5
PIZZATRON_CANDY_COINS_PER_PIZZA = 10
PIZZATRON_TIP_START = 10
PIZZATRON_TIP_STEP = 5
PIZZATRON_TIP_MAX = 35
PIZZATRON_TIP_STREAK_START = 5  # tip begins on the 5th consecutive correct
PIZZATRON_SPECIALTY_ORDER_COUNT = 3
PIZZATRON_CHEFS_HAT_CORRECT = 20
PIZZATRON_PIZZA_CHEF_CORRECT = 30
PIZZATRON_PERFECT_NORMAL_COINS = 1085
PIZZATRON_PERFECT_CANDY_COINS = 1285
# Soft anti-cheat: perfect candy ×10 client units; stamp-double stays under.
PIZZATRON_MAX_CLIENT_SCORE = 50_000

# Timeline stamps.json group 54 (Disney Pizzatron 3000).
_PIZZATRON_STAMP_KIND_IDS: dict[PizzatronStampKind, int] = {
    PizzatronStampKind.FOOD_FIASCO: 392,
    PizzatronStampKind.JUST_DESSERT: 394,
    PizzatronStampKind.CHEFS_HAT: 396,
    PizzatronStampKind.SPICE_SEA: 398,
    PizzatronStampKind.COCOA_BEANS: 400,
    PizzatronStampKind.FIERY_SQUIDS: 402,
    PizzatronStampKind.CANDY_LAND: 404,
    PizzatronStampKind.PIZZA_CHEF: 406,
    PizzatronStampKind.PIZZA_MASTER: 408,
    PizzatronStampKind.DESSERT_CHEF: 410,
}
PIZZATRON_STAMP_KIND_IDS: Mapping[PizzatronStampKind, int] = MappingProxyType(
    _PIZZATRON_STAMP_KIND_IDS
)

PIZZATRON_STAMP_IDS: tuple[int, ...] = tuple(sorted(PIZZATRON_STAMP_KIND_IDS.values()))


@dataclass(frozen=True, slots=True)
class PizzatronPizzaResult:
    """One conveyor pizza attempt for wiki scoring (not inbound XT)."""

    correct: bool
    order: PizzatronOrderKind = PizzatronOrderKind.OTHER


@dataclass(frozen=True, slots=True)
class PizzatronRunSummary:
    """Server-side reconstruction helpers for wiki scoring (not inbound XT)."""

    mode: PizzatronMode = PizzatronMode.NORMAL
    pizzas: tuple[PizzatronPizzaResult, ...] = ()
    # Convenience overrides when a full pizza sequence is unnecessary.
    correct_count: int | None = None
    mistake_count: int | None = None
    max_streak: int | None = None
    specialty_counts: Mapping[PizzatronOrderKind, int] | None = None
    # Override: treat as the client ``zo`` score (points).
    settle_score: int | None = None


@dataclass(frozen=True, slots=True)
class PizzatronSettle:
    """Coins after ÷10 credit (+ optional all-stamps double) and stamp fields."""

    score: int
    coins: int
    doubled: bool
    stamp_info: GameEndStampInfo


@dataclass(frozen=True, slots=True)
class PizzatronRules:
    """Authoritative Pizzatron 3000 scoring + stamp end-screen surface."""

    rules_key: SoloGameRulesKey = SoloGameRulesKey.PIZZATRON
    room_ext_id: int = PIZZATRON_ROOM_EXT_ID
    stamp_group_id: int = PIZZATRON_STAMP_GROUP_ID
    max_correct: int = PIZZATRON_MAX_CORRECT
    max_mistakes: int = PIZZATRON_MAX_MISTAKES
    normal_coins_per_pizza: int = PIZZATRON_NORMAL_COINS_PER_PIZZA
    candy_coins_per_pizza: int = PIZZATRON_CANDY_COINS_PER_PIZZA
    tip_start: int = PIZZATRON_TIP_START
    tip_step: int = PIZZATRON_TIP_STEP
    tip_max: int = PIZZATRON_TIP_MAX
    tip_streak_start: int = PIZZATRON_TIP_STREAK_START
    specialty_order_count: int = PIZZATRON_SPECIALTY_ORDER_COUNT
    chefs_hat_correct: int = PIZZATRON_CHEFS_HAT_CORRECT
    pizza_chef_correct: int = PIZZATRON_PIZZA_CHEF_CORRECT
    perfect_normal_coins: int = PIZZATRON_PERFECT_NORMAL_COINS
    perfect_candy_coins: int = PIZZATRON_PERFECT_CANDY_COINS
    score_divisor: int = DEFAULT_SCORE_COIN_DIVISOR
    max_client_score: int = PIZZATRON_MAX_CLIENT_SCORE
    max_coins: int = DEFAULT_MAX_SETTLE_COINS
    stamp_ids: tuple[int, ...] = PIZZATRON_STAMP_IDS
    stamp_kind_ids: Mapping[PizzatronStampKind, int] | None = PIZZATRON_STAMP_KIND_IDS

    def coins_per_correct(self, mode: PizzatronMode) -> int:
        match mode:
            case PizzatronMode.NORMAL:
                return self.normal_coins_per_pizza
            case PizzatronMode.CANDY:
                return self.candy_coins_per_pizza

    def tip_for_streak_position(self, streak_position: int) -> int:
        """Wiki tip for the Nth consecutive correct pizza (1-indexed).

        Tip begins at the 5th in a row (10 coins), then +5 every five further
        correct pizzas, capped at 35.
        """
        if streak_position < self.tip_streak_start:
            return 0
        tiers = (streak_position - self.tip_streak_start) // self.tip_streak_start
        return min(self.tip_start + tiers * self.tip_step, self.tip_max)

    def _counts_from_run(
        self, run: PizzatronRunSummary
    ) -> tuple[int, int, int, dict[PizzatronOrderKind, int]]:
        if run.pizzas:
            correct = 0
            mistakes = 0
            streak = 0
            max_streak = 0
            specialty: dict[PizzatronOrderKind, int] = {}
            for pizza in run.pizzas:
                if pizza.correct:
                    correct += 1
                    streak += 1
                    max_streak = max(max_streak, streak)
                    if pizza.order is not PizzatronOrderKind.OTHER:
                        specialty[pizza.order] = specialty.get(pizza.order, 0) + 1
                else:
                    mistakes += 1
                    streak = 0
            if run.correct_count is not None and run.correct_count != correct:
                raise MatchError(MatchFailureKind.SCORE_REJECTED)
            if run.mistake_count is not None and run.mistake_count != mistakes:
                raise MatchError(MatchFailureKind.SCORE_REJECTED)
            return correct, mistakes, max_streak, specialty

        correct = int(run.correct_count or 0)
        mistakes = int(run.mistake_count or 0)
        max_streak = int(
            run.max_streak if run.max_streak is not None else correct
        )
        specialty = dict(run.specialty_counts or {})
        return correct, mistakes, max_streak, specialty

    def wiki_coins_for_run(self, run: PizzatronRunSummary) -> int:
        """Wiki coin total credited for the run (before Timeline ÷10 encoding)."""
        correct, mistakes, _max_streak, _specialty = self._counts_from_run(run)
        if correct < 0 or mistakes < 0:
            raise MatchError(MatchFailureKind.SCORE_REJECTED)
        if correct > self.max_correct or mistakes > self.max_mistakes:
            raise MatchError(MatchFailureKind.SCORE_REJECTED)

        base = correct * self.coins_per_correct(run.mode)
        if run.pizzas:
            tips = 0
            streak = 0
            for pizza in run.pizzas:
                if not pizza.correct:
                    streak = 0
                    continue
                streak += 1
                tips += self.tip_for_streak_position(streak)
            return base + tips

        # Compact path: assume one unbroken streak of ``correct`` (no mid-run
        # tip resets) — matches wiki perfect-run ceilings when mistakes == 0.
        if mistakes > 0 and run.max_streak is None:
            # Without a pizza sequence we cannot reconstruct tip resets.
            raise MatchError(MatchFailureKind.SCORE_REJECTED)
        tips = 0
        for position in range(1, correct + 1):
            tips += self.tip_for_streak_position(position)
        return base + tips

    def client_score_for_run(self, run: PizzatronRunSummary) -> int:
        """Client-reported ``zo`` score so Timeline ``round(score / 10)`` → wiki coins."""
        if run.settle_score is not None:
            if run.settle_score < 0:
                raise MatchError(MatchFailureKind.SCORE_REJECTED)
            return int(run.settle_score)
        return self.wiki_coins_for_run(run) * self.score_divisor

    def stamp_kinds_for_run(
        self, run: PizzatronRunSummary
    ) -> frozenset[PizzatronStampKind]:
        """Wiki stamp kinds implied by a reconstructed run (not inbound XT)."""
        correct, mistakes, _max_streak, specialty = self._counts_from_run(run)
        kinds: set[PizzatronStampKind] = set()

        if mistakes >= self.specialty_order_count:
            kinds.add(PizzatronStampKind.FOOD_FIASCO)
        if run.mode is PizzatronMode.CANDY:
            kinds.add(PizzatronStampKind.JUST_DESSERT)

        # Wiki "without any mistakes" = zero mistakes in the settle run.
        flawless = mistakes == 0
        if flawless and correct >= self.chefs_hat_correct:
            kinds.add(PizzatronStampKind.CHEFS_HAT)
        if flawless and correct >= self.pizza_chef_correct:
            kinds.add(PizzatronStampKind.PIZZA_CHEF)
        if flawless and correct >= self.max_correct:
            if run.mode is PizzatronMode.NORMAL:
                kinds.add(PizzatronStampKind.PIZZA_MASTER)
            else:
                kinds.add(PizzatronStampKind.DESSERT_CHEF)

        if specialty.get(PizzatronOrderKind.HOT_SAUCE_SHRIMP, 0) >= (
            self.specialty_order_count
        ):
            kinds.add(PizzatronStampKind.SPICE_SEA)
        if specialty.get(PizzatronOrderKind.HOT_SAUCE_SQUID, 0) >= (
            self.specialty_order_count
        ):
            kinds.add(PizzatronStampKind.FIERY_SQUIDS)
        if specialty.get(PizzatronOrderKind.CHOCOLATE_JELLYBEAN, 0) >= (
            self.specialty_order_count
        ):
            kinds.add(PizzatronStampKind.COCOA_BEANS)
        if specialty.get(PizzatronOrderKind.PINK_SAUCE_MARSHMALLOW, 0) >= (
            self.specialty_order_count
        ):
            kinds.add(PizzatronStampKind.CANDY_LAND)
        return frozenset(kinds)

    def stamp_ids_for_kinds(
        self,
        kinds: Sequence[PizzatronStampKind] | frozenset[PizzatronStampKind],
    ) -> tuple[int, ...]:
        mapping = self.stamp_kind_ids or {}
        return tuple(sorted({mapping[kind] for kind in kinds if kind in mapping}))

    def coins_for_score(self, score: int) -> int:
        """Map client score → coins (Timeline ``round(score / 10)``)."""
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
        owned_in_group = sorted(
            stamp_id for stamp_id in owned_stamp_ids if stamp_id in group
        )
        recent_in_group = [
            stamp_id for stamp_id in recent_stamp_ids if stamp_id in group
        ]
        owned_all = (
            int(total_stamps) if total_stamps is not None else len(owned_stamp_ids)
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
    ) -> PizzatronSettle:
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
        return PizzatronSettle(
            score=score,
            coins=coins,
            doubled=doubled,
            stamp_info=stamp_info,
        )


PIZZATRON_RULES = PizzatronRules()

PIZZATRON = MiniGameDefinition(
    key="pizzatron",
    name="Pizzatron 3000",
    room_ext_id=PIZZATRON_ROOM_EXT_ID,
    score_mode=ScoreCreditMode.DIVIDE_BY_TEN,
    rules_key=SoloGameRulesKey.PIZZATRON.value,
    stamp_ids=PIZZATRON_STAMP_IDS,
)

__all__ = [
    "PIZZATRON",
    "PIZZATRON_CANDY_COINS_PER_PIZZA",
    "PIZZATRON_CHEFS_HAT_CORRECT",
    "PIZZATRON_MAX_CLIENT_SCORE",
    "PIZZATRON_MAX_CORRECT",
    "PIZZATRON_MAX_MISTAKES",
    "PIZZATRON_NORMAL_COINS_PER_PIZZA",
    "PIZZATRON_PERFECT_CANDY_COINS",
    "PIZZATRON_PERFECT_NORMAL_COINS",
    "PIZZATRON_PIZZA_CHEF_CORRECT",
    "PIZZATRON_ROOM_EXT_ID",
    "PIZZATRON_RULES",
    "PIZZATRON_SPECIALTY_ORDER_COUNT",
    "PIZZATRON_STAMP_GROUP_ID",
    "PIZZATRON_STAMP_IDS",
    "PIZZATRON_STAMP_KIND_IDS",
    "PIZZATRON_TIP_MAX",
    "PIZZATRON_TIP_START",
    "PIZZATRON_TIP_STEP",
    "PIZZATRON_TIP_STREAK_START",
    "GameEndStampInfo",
    "PizzatronPizzaResult",
    "PizzatronRules",
    "PizzatronRunSummary",
    "PizzatronSettle",
]
