"""Jet Pack Adventure (room 906) — solo score / rules / stamps surface.

Clean-room (Apache-2.0): Timeline solo ``zo`` settle + Club Penguin wiki
gameplay/scoring as primary (wiki verifies Timeline); MIT Houdini ``zo`` stamp
end-screen field shape secondary. No GPL Timeline source copied.

Timeline ``handleGameOver`` credits ``round(score / 10)`` for solo ``Game``
rooms (including 906) and doubles when the room stamp group is complete.
Timeline crumbs bind Jet Pack Adventure ``stamp_group_id`` **11** (Disney ids
37–50, 202–205). Houdini lists 906 in ``default_score_games`` (RAW) — Times.io
follows **Timeline** primary, not Houdini RAW. Shared arcade session spine
keeps the end-screen until ``z#lz``; ``zo`` stamp fields use
:class:`GameEndStampInfo`.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from types import MappingProxyType

from timesio.domain.game_session import MiniGameDefinition, ScoreCreditMode
from timesio.domain.games.end_stamp import GameEndStampInfo
from timesio.domain.match import DEFAULT_MAX_SETTLE_COINS, DEFAULT_SCORE_COIN_DIVISOR
from timesio.enums import (
    JetPackCollectable,
    JetPackStampKind,
    MatchFailureKind,
    SoloGameRulesKey,
)
from timesio.errors import MatchError
from timesio.protocol.adapters.stamp import stamps_pipe_string

JET_PACK_ROOM_EXT_ID = 906
JET_PACK_STAMP_GROUP_ID = 11
JET_PACK_LEVEL_COUNT = 5
JET_PACK_STARTING_LIVES = 2  # current pack + spare (wiki "extra jet pack")
JET_PACK_MAX_LIVES = 6  # starting + four 1-ups
JET_PACK_COIN_1_VALUE = 1
JET_PACK_COIN_10_VALUE = 10
JET_PACK_FUEL_BONUS_MAX = 50  # wiki: 100% fuel → 50 coins; 0% → 0
JET_PACK_ACE_PILOT_BONUS_COINS = 1000
JET_PACK_KERCHING_COINS = 650
JET_PACK_PUFFLE_BONUS_COINS = 200
JET_PACK_PUFFLE_PLUS_COINS = 450
JET_PACK_ONE_UP_LEADER_COUNT = 2
JET_PACK_ONE_UP_TOTAL = 4  # levels 2–5 each hide one
# Soft anti-cheat: Ace Pilot 1000×10 client units; high coin runs stay well below.
JET_PACK_MAX_CLIENT_SCORE = 500_000

# Wiki / RPF fuel-can counts per level (Fuel Rank + Fuel Command).
JET_PACK_FUEL_CANS_PER_LEVEL: tuple[int, ...] = (5, 4, 5, 8, 4)
JET_PACK_TOTAL_FUEL_CANS = sum(JET_PACK_FUEL_CANS_PER_LEVEL)

# Timeline stamps.json group 11 (Disney Jet Pack Adventure).
_JET_PACK_STAMP_KIND_IDS: dict[JetPackStampKind, int] = {
    JetPackStampKind.LIFT_OFF: 37,
    JetPackStampKind.FUEL_RANK_1: 38,
    JetPackStampKind.JET_PACK_5: 39,
    JetPackStampKind.CRASH: 40,
    JetPackStampKind.FUEL_RANK_2: 41,
    JetPackStampKind.FUEL_RANK_3: 42,
    JetPackStampKind.FUEL_RANK_4: 43,
    JetPackStampKind.FUEL_RANK_5: 44,
    JetPackStampKind.ONE_UP_LEADER: 45,
    JetPackStampKind.KERCHING: 46,
    JetPackStampKind.FUEL_COMMAND: 47,
    JetPackStampKind.FUEL_WINGS: 48,
    JetPackStampKind.ONE_UP_CAPTAIN: 49,
    JetPackStampKind.ACE_PILOT: 50,
    JetPackStampKind.PUFFLE_PILOT: 202,
    JetPackStampKind.PUFFLE_BONUS: 203,
    JetPackStampKind.PUFFLE_PLUS: 204,
    JetPackStampKind.PUFFLE_BOOST: 205,
}
JET_PACK_STAMP_KIND_IDS: Mapping[JetPackStampKind, int] = MappingProxyType(
    _JET_PACK_STAMP_KIND_IDS
)

JET_PACK_STAMP_IDS: tuple[int, ...] = tuple(sorted(JET_PACK_STAMP_KIND_IDS.values()))

_FUEL_RANK_KINDS: tuple[JetPackStampKind, ...] = (
    JetPackStampKind.FUEL_RANK_1,
    JetPackStampKind.FUEL_RANK_2,
    JetPackStampKind.FUEL_RANK_3,
    JetPackStampKind.FUEL_RANK_4,
    JetPackStampKind.FUEL_RANK_5,
)


@dataclass(frozen=True, slots=True)
class JetPackRunSummary:
    """Server-side reconstruction helpers for wiki scoring (not inbound XT)."""

    levels_completed: int = 0
    coin_ones: int = 0
    coin_tens: int = 0
    fuel_cans_by_level: tuple[int, ...] = ()
    one_ups: int = 0
    # Fraction of fuel remaining at each completed level landing (0.0–1.0).
    fuel_remaining_by_level: tuple[float, ...] = ()
    returned_to_launch_pad: bool = False
    crash_landed_forest: bool = False
    fuel_while_falling: bool = False
    green_puffle: bool = False
    puffle_coins: int = 0
    puffle_boost: bool = False
    # Override coin-scale path: treat as the client ``zo`` score (points).
    settle_score: int | None = None


@dataclass(frozen=True, slots=True)
class JetPackSettle:
    """Coins after ÷10 credit (+ optional all-stamps double) and stamp fields."""

    score: int
    coins: int
    doubled: bool
    stamp_info: GameEndStampInfo


@dataclass(frozen=True, slots=True)
class JetPackRules:
    """Authoritative Jet Pack Adventure scoring + stamp end-screen surface."""

    rules_key: SoloGameRulesKey = SoloGameRulesKey.JET_PACK
    room_ext_id: int = JET_PACK_ROOM_EXT_ID
    stamp_group_id: int = JET_PACK_STAMP_GROUP_ID
    level_count: int = JET_PACK_LEVEL_COUNT
    starting_lives: int = JET_PACK_STARTING_LIVES
    max_lives: int = JET_PACK_MAX_LIVES
    fuel_cans_per_level: tuple[int, ...] = JET_PACK_FUEL_CANS_PER_LEVEL
    fuel_bonus_max: int = JET_PACK_FUEL_BONUS_MAX
    ace_pilot_bonus_coins: int = JET_PACK_ACE_PILOT_BONUS_COINS
    kerching_coins: int = JET_PACK_KERCHING_COINS
    puffle_bonus_coins: int = JET_PACK_PUFFLE_BONUS_COINS
    puffle_plus_coins: int = JET_PACK_PUFFLE_PLUS_COINS
    one_up_leader_count: int = JET_PACK_ONE_UP_LEADER_COUNT
    one_up_total: int = JET_PACK_ONE_UP_TOTAL
    score_divisor: int = DEFAULT_SCORE_COIN_DIVISOR
    max_client_score: int = JET_PACK_MAX_CLIENT_SCORE
    max_coins: int = DEFAULT_MAX_SETTLE_COINS
    stamp_ids: tuple[int, ...] = JET_PACK_STAMP_IDS
    stamp_kind_ids: Mapping[JetPackStampKind, int] | None = JET_PACK_STAMP_KIND_IDS

    def coins_for_collectable(self, collectable: JetPackCollectable) -> int:
        match collectable:
            case JetPackCollectable.COIN_1:
                return JET_PACK_COIN_1_VALUE
            case JetPackCollectable.COIN_10:
                return JET_PACK_COIN_10_VALUE
            case JetPackCollectable.FUEL | JetPackCollectable.ONE_UP:
                return 0

    def fuel_bonus_for_fraction(self, fuel_fraction: float) -> int:
        """Wiki end-of-level fuel bonus: 100% → 50 coins, 0% → 0 (linear)."""
        if fuel_fraction < 0.0 or fuel_fraction > 1.0:
            raise MatchError(MatchFailureKind.SCORE_REJECTED)
        return int(round(fuel_fraction * self.fuel_bonus_max))

    def collected_pickup_coins(self, run: JetPackRunSummary) -> int:
        if run.coin_ones < 0 or run.coin_tens < 0:
            raise MatchError(MatchFailureKind.SCORE_REJECTED)
        return (
            int(run.coin_ones) * JET_PACK_COIN_1_VALUE
            + int(run.coin_tens) * JET_PACK_COIN_10_VALUE
        )

    def fuel_bonus_coins(self, run: JetPackRunSummary) -> int:
        total = 0
        for fraction in run.fuel_remaining_by_level:
            total += self.fuel_bonus_for_fraction(fraction)
        return total

    def is_ace_pilot_run(self, run: JetPackRunSummary) -> bool:
        """Wiki Ace Pilot: finish all levels with zero coin pickups (no puffle)."""
        return (
            run.levels_completed >= self.level_count
            and self.collected_pickup_coins(run) == 0
            and not run.green_puffle
        )

    def wiki_coins_for_run(self, run: JetPackRunSummary) -> int:
        """Wiki coin total credited for the run (before Timeline ÷10 encoding)."""
        if run.levels_completed < 0 or run.levels_completed > self.level_count:
            raise MatchError(MatchFailureKind.SCORE_REJECTED)
        if run.one_ups < 0 or run.one_ups > self.one_up_total:
            raise MatchError(MatchFailureKind.SCORE_REJECTED)
        if run.puffle_coins < 0:
            raise MatchError(MatchFailureKind.SCORE_REJECTED)
        if len(run.fuel_cans_by_level) > self.level_count:
            raise MatchError(MatchFailureKind.SCORE_REJECTED)
        if any(count < 0 for count in run.fuel_cans_by_level):
            raise MatchError(MatchFailureKind.SCORE_REJECTED)
        for index, count in enumerate(run.fuel_cans_by_level):
            if count > self.fuel_cans_per_level[index]:
                raise MatchError(MatchFailureKind.SCORE_REJECTED)
        if len(run.fuel_remaining_by_level) > run.levels_completed:
            raise MatchError(MatchFailureKind.SCORE_REJECTED)

        collected = self.collected_pickup_coins(run)
        if self.is_ace_pilot_run(run):
            # Ace Pilot dump-fuel path: wiki awards the 1000-coin pilot bonus.
            return self.ace_pilot_bonus_coins
        return collected + self.fuel_bonus_coins(run)

    def client_score_for_run(self, run: JetPackRunSummary) -> int:
        """Client-reported ``zo`` score so Timeline ``round(score / 10)`` → wiki coins."""
        if run.settle_score is not None:
            if run.settle_score < 0:
                raise MatchError(MatchFailureKind.SCORE_REJECTED)
            return int(run.settle_score)
        return self.wiki_coins_for_run(run) * self.score_divisor

    def fuel_rank_complete(self, run: JetPackRunSummary, level_index: int) -> bool:
        if level_index < 0 or level_index >= self.level_count:
            return False
        if level_index >= len(run.fuel_cans_by_level):
            return False
        return run.fuel_cans_by_level[level_index] >= self.fuel_cans_per_level[level_index]

    def all_fuel_ranks_complete(self, run: JetPackRunSummary) -> bool:
        return all(
            self.fuel_rank_complete(run, index) for index in range(self.level_count)
        )

    def stamp_kinds_for_run(self, run: JetPackRunSummary) -> frozenset[JetPackStampKind]:
        """Wiki stamp kinds implied by a reconstructed run (not inbound XT)."""
        kinds: set[JetPackStampKind] = set()
        coins = self.wiki_coins_for_run(run)

        if run.returned_to_launch_pad:
            kinds.add(JetPackStampKind.LIFT_OFF)
        for index, kind in enumerate(_FUEL_RANK_KINDS):
            if self.fuel_rank_complete(run, index):
                kinds.add(kind)
        if run.levels_completed >= self.level_count:
            kinds.add(JetPackStampKind.JET_PACK_5)
        if run.crash_landed_forest:
            kinds.add(JetPackStampKind.CRASH)
        if run.one_ups >= self.one_up_leader_count:
            kinds.add(JetPackStampKind.ONE_UP_LEADER)
        if coins >= self.kerching_coins:
            kinds.add(JetPackStampKind.KERCHING)
        if self.all_fuel_ranks_complete(run):
            kinds.add(JetPackStampKind.FUEL_COMMAND)
        if run.fuel_while_falling:
            kinds.add(JetPackStampKind.FUEL_WINGS)
        if run.one_ups >= self.one_up_total:
            kinds.add(JetPackStampKind.ONE_UP_CAPTAIN)
        if self.is_ace_pilot_run(run):
            kinds.add(JetPackStampKind.ACE_PILOT)
        if run.green_puffle:
            kinds.add(JetPackStampKind.PUFFLE_PILOT)
        if run.puffle_coins >= self.puffle_bonus_coins:
            kinds.add(JetPackStampKind.PUFFLE_BONUS)
        if run.puffle_coins >= self.puffle_plus_coins:
            kinds.add(JetPackStampKind.PUFFLE_PLUS)
        if run.puffle_boost:
            kinds.add(JetPackStampKind.PUFFLE_BOOST)
        return frozenset(kinds)

    def stamp_ids_for_kinds(
        self,
        kinds: Sequence[JetPackStampKind] | frozenset[JetPackStampKind],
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
    ) -> JetPackSettle:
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
        return JetPackSettle(
            score=score,
            coins=coins,
            doubled=doubled,
            stamp_info=stamp_info,
        )


JET_PACK_RULES = JetPackRules()

JET_PACK = MiniGameDefinition(
    key="jetpack",
    name="Jet Pack Adventure",
    room_ext_id=JET_PACK_ROOM_EXT_ID,
    score_mode=ScoreCreditMode.DIVIDE_BY_TEN,
    rules_key=SoloGameRulesKey.JET_PACK.value,
    stamp_ids=JET_PACK_STAMP_IDS,
)

__all__ = [
    "JET_PACK",
    "JET_PACK_ACE_PILOT_BONUS_COINS",
    "JET_PACK_COIN_10_VALUE",
    "JET_PACK_COIN_1_VALUE",
    "JET_PACK_FUEL_BONUS_MAX",
    "JET_PACK_FUEL_CANS_PER_LEVEL",
    "JET_PACK_KERCHING_COINS",
    "JET_PACK_LEVEL_COUNT",
    "JET_PACK_MAX_CLIENT_SCORE",
    "JET_PACK_MAX_LIVES",
    "JET_PACK_ONE_UP_LEADER_COUNT",
    "JET_PACK_ONE_UP_TOTAL",
    "JET_PACK_PUFFLE_BONUS_COINS",
    "JET_PACK_PUFFLE_PLUS_COINS",
    "JET_PACK_ROOM_EXT_ID",
    "JET_PACK_RULES",
    "JET_PACK_STARTING_LIVES",
    "JET_PACK_STAMP_GROUP_ID",
    "JET_PACK_STAMP_IDS",
    "JET_PACK_STAMP_KIND_IDS",
    "JET_PACK_TOTAL_FUEL_CANS",
    "GameEndStampInfo",
    "JetPackRules",
    "JetPackRunSummary",
    "JetPackSettle",
]
