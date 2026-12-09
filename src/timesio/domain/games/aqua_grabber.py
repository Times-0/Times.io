"""Aqua Grabber (room 916) — solo score / rules / stamps surface.

Clean-room (Apache-2.0): Timeline solo ``zo`` settle + Club Penguin wiki
gameplay/scoring as primary (wiki verifies Timeline); MIT Houdini ``zo`` stamp
end-screen field shape secondary. No GPL Timeline source copied.

Timeline ``handleGameOver`` credits ``round(score / 10)`` for solo ``Game``
rooms (including 916) and doubles when the room stamp group is complete.
Timeline crumbs bind Aqua Grabber ``stamp_group_id`` **13** (Disney ids
72–89, 91–92). Houdini lists 916 in ``default_score_games`` (RAW) — Times.io
follows **Timeline** primary, not Houdini RAW. Wiki treasure values are coins;
client ``zo`` score encodes ``wiki_coins * 10`` so ÷10 yields wiki coins.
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
    AquaGrabberArea,
    AquaGrabberMission,
    AquaGrabberStampKind,
    AquaGrabberTreasure,
    MatchFailureKind,
    SoloGameRulesKey,
)
from timesio.errors import MatchError
from timesio.protocol.adapters.stamp import stamps_pipe_string

AQUA_GRABBER_ROOM_EXT_ID = 916
AQUA_GRABBER_STAMP_GROUP_ID = 13
AQUA_GRABBER_STARTING_LIVES = 3
AQUA_GRABBER_MAX_LIVES = 3
AQUA_GRABBER_WHITE_PEARL_COUNT = 4
AQUA_GRABBER_BARREL_COUNT = 5
AQUA_GRABBER_MAX_CRAB_GOLD_GRABS = 10
AQUA_GRABBER_CLAM_TIME_TRIAL_SECONDS = 60  # wiki
AQUA_GRABBER_SODA_TIME_TRIAL_SECONDS = 240  # wiki (Help Force cites ~3 min)
# Soft anti-cheat: Help Force ~2350 coins / stamp-double ~4700; leave headroom.
AQUA_GRABBER_MAX_CLIENT_SCORE = 50_000

# Wiki coin table (treasure → coins when returned to the net).
_AQUA_GRABBER_TREASURE_COINS: dict[AquaGrabberTreasure, int] = {
    AquaGrabberTreasure.PEARL_SHAPED_ROCK: 1,
    AquaGrabberTreasure.WHITE_PEARL: 25,
    AquaGrabberTreasure.BLACK_PEARL: 50,
    AquaGrabberTreasure.GRAND_PEARL: 300,
    AquaGrabberTreasure.CREAM_SODA_BARREL: 50,
    AquaGrabberTreasure.AMETHYST: 600,
    AquaGrabberTreasure.EMERALD: 500,
    AquaGrabberTreasure.CRAB_GOLD: 20,
    AquaGrabberTreasure.WORM: 0,  # stamp bait; wiki lists no coin value
    AquaGrabberTreasure.FLUFFY: 200,
    AquaGrabberTreasure.MULLET: 1000,
}
AQUA_GRABBER_TREASURE_COINS: Mapping[AquaGrabberTreasure, int] = MappingProxyType(
    _AQUA_GRABBER_TREASURE_COINS
)

# Timeline stamps.json group 13 (Disney Aqua Grabber).
_AQUA_GRABBER_STAMP_KIND_IDS: dict[AquaGrabberStampKind, int] = {
    AquaGrabberStampKind.SQUID_SPOTTER: 72,
    AquaGrabberStampKind.AQUA_PUFFLE: 73,
    AquaGrabberStampKind.SODA_SUCCESS: 74,
    AquaGrabberStampKind.CLAM_SUCCESS: 75,
    AquaGrabberStampKind.SODA_MASTER: 76,
    AquaGrabberStampKind.CLAM_MASTER: 77,
    AquaGrabberStampKind.GET_FLUFFY: 78,
    AquaGrabberStampKind.GET_THE_WORM: 79,
    AquaGrabberStampKind.BUBBLE_CATCH: 80,
    AquaGrabberStampKind.PEARL_CAPTURE: 81,
    AquaGrabberStampKind.CLAM_TREASURE: 82,
    AquaGrabberStampKind.SODA_TREASURE: 83,
    AquaGrabberStampKind.CLAM_COMPRESS: 84,
    AquaGrabberStampKind.SODA_COMPRESS: 85,
    AquaGrabberStampKind.CLAM_PRESSURE: 86,
    AquaGrabberStampKind.SODA_PRESSURE: 87,
    AquaGrabberStampKind.CLAM_TIMER: 88,
    AquaGrabberStampKind.SODA_TIMER: 89,
    AquaGrabberStampKind.CRABS_TREASURE: 91,
    AquaGrabberStampKind.MULLET_CAPTURE: 92,
}
AQUA_GRABBER_STAMP_KIND_IDS: Mapping[AquaGrabberStampKind, int] = MappingProxyType(
    _AQUA_GRABBER_STAMP_KIND_IDS
)

AQUA_GRABBER_STAMP_IDS: tuple[int, ...] = tuple(
    sorted(AQUA_GRABBER_STAMP_KIND_IDS.values())
)


@dataclass(frozen=True, slots=True)
class AquaGrabberPickup:
    """One treasure returned to the net (not inbound XT)."""

    treasure: AquaGrabberTreasure
    count: int = 1


@dataclass(frozen=True, slots=True)
class AquaGrabberRunSummary:
    """Server-side reconstruction helpers for wiki scoring (not inbound XT)."""

    area: AquaGrabberArea = AquaGrabberArea.CLAM_WATERS
    mission: AquaGrabberMission = AquaGrabberMission.MAIN_TREASURE
    pickups: tuple[AquaGrabberPickup, ...] = ()
    lives_remaining: int = AQUA_GRABBER_STARTING_LIVES
    lives_lost: int = 0
    pink_puffle: bool = False
    bubble_caught: bool = False
    spotted_squid: bool = False
    level_completed: bool = False
    # Override: treat as the client ``zo`` score (points = wiki coins × 10).
    settle_score: int | None = None


@dataclass(frozen=True, slots=True)
class AquaGrabberSettle:
    """Coins after ÷10 credit (+ optional all-stamps double) and stamp fields."""

    score: int
    coins: int
    doubled: bool
    stamp_info: GameEndStampInfo


@dataclass(frozen=True, slots=True)
class AquaGrabberRules:
    """Authoritative Aqua Grabber scoring + stamp end-screen surface."""

    rules_key: SoloGameRulesKey = SoloGameRulesKey.AQUA_GRABBER
    room_ext_id: int = AQUA_GRABBER_ROOM_EXT_ID
    stamp_group_id: int = AQUA_GRABBER_STAMP_GROUP_ID
    starting_lives: int = AQUA_GRABBER_STARTING_LIVES
    max_lives: int = AQUA_GRABBER_MAX_LIVES
    white_pearl_count: int = AQUA_GRABBER_WHITE_PEARL_COUNT
    barrel_count: int = AQUA_GRABBER_BARREL_COUNT
    max_crab_gold_grabs: int = AQUA_GRABBER_MAX_CRAB_GOLD_GRABS
    clam_time_trial_seconds: int = AQUA_GRABBER_CLAM_TIME_TRIAL_SECONDS
    soda_time_trial_seconds: int = AQUA_GRABBER_SODA_TIME_TRIAL_SECONDS
    score_divisor: int = DEFAULT_SCORE_COIN_DIVISOR
    max_client_score: int = AQUA_GRABBER_MAX_CLIENT_SCORE
    max_coins: int = DEFAULT_MAX_SETTLE_COINS
    stamp_ids: tuple[int, ...] = AQUA_GRABBER_STAMP_IDS
    stamp_kind_ids: Mapping[AquaGrabberStampKind, int] | None = (
        AQUA_GRABBER_STAMP_KIND_IDS
    )

    def coins_for_treasure(self, treasure: AquaGrabberTreasure) -> int:
        return int(AQUA_GRABBER_TREASURE_COINS[treasure])

    def pickup_count(
        self,
        run: AquaGrabberRunSummary,
        treasure: AquaGrabberTreasure,
    ) -> int:
        return sum(
            int(pickup.count)
            for pickup in run.pickups
            if pickup.treasure is treasure
        )

    def wiki_coins_for_run(self, run: AquaGrabberRunSummary) -> int:
        """Wiki coin total for treasures returned to the net."""
        total = 0
        for pickup in run.pickups:
            if pickup.count < 0:
                raise MatchError(MatchFailureKind.SCORE_REJECTED)
            total += self.coins_for_treasure(pickup.treasure) * int(pickup.count)
        if self.pickup_count(run, AquaGrabberTreasure.WHITE_PEARL) > self.white_pearl_count:
            raise MatchError(MatchFailureKind.SCORE_REJECTED)
        if self.pickup_count(run, AquaGrabberTreasure.CREAM_SODA_BARREL) > self.barrel_count:
            raise MatchError(MatchFailureKind.SCORE_REJECTED)
        if self.pickup_count(run, AquaGrabberTreasure.CRAB_GOLD) > self.max_crab_gold_grabs:
            raise MatchError(MatchFailureKind.SCORE_REJECTED)
        if self.pickup_count(run, AquaGrabberTreasure.BLACK_PEARL) > 1:
            raise MatchError(MatchFailureKind.SCORE_REJECTED)
        if self.pickup_count(run, AquaGrabberTreasure.GRAND_PEARL) > 1:
            raise MatchError(MatchFailureKind.SCORE_REJECTED)
        if self.pickup_count(run, AquaGrabberTreasure.AMETHYST) > 1:
            raise MatchError(MatchFailureKind.SCORE_REJECTED)
        if self.pickup_count(run, AquaGrabberTreasure.EMERALD) > 1:
            raise MatchError(MatchFailureKind.SCORE_REJECTED)
        if self.pickup_count(run, AquaGrabberTreasure.MULLET) > 1:
            raise MatchError(MatchFailureKind.SCORE_REJECTED)
        if self.pickup_count(run, AquaGrabberTreasure.FLUFFY) > 1:
            raise MatchError(MatchFailureKind.SCORE_REJECTED)
        if self.pickup_count(run, AquaGrabberTreasure.WORM) > 1:
            raise MatchError(MatchFailureKind.SCORE_REJECTED)
        if self.pickup_count(run, AquaGrabberTreasure.PEARL_SHAPED_ROCK) > 1:
            raise MatchError(MatchFailureKind.SCORE_REJECTED)
        # Emerald requires leaving the crab gold pile untouched.
        if (
            self.pickup_count(run, AquaGrabberTreasure.EMERALD) > 0
            and self.pickup_count(run, AquaGrabberTreasure.CRAB_GOLD) > 0
        ):
            raise MatchError(MatchFailureKind.SCORE_REJECTED)
        return total

    def client_score_for_run(self, run: AquaGrabberRunSummary) -> int:
        """Client-reported ``zo`` score (wiki coins × 10; Timeline ÷10 → coins)."""
        if run.settle_score is not None:
            if run.settle_score < 0:
                raise MatchError(MatchFailureKind.SCORE_REJECTED)
            return int(run.settle_score)
        if run.lives_lost < 0 or run.lives_remaining < 0:
            raise MatchError(MatchFailureKind.SCORE_REJECTED)
        return self.wiki_coins_for_run(run) * self.score_divisor

    def time_trial_seconds(self, area: AquaGrabberArea) -> int:
        match area:
            case AquaGrabberArea.CLAM_WATERS:
                return self.clam_time_trial_seconds
            case AquaGrabberArea.SODA_SEAS:
                return self.soda_time_trial_seconds

    def stamp_kinds_for_run(
        self,
        run: AquaGrabberRunSummary,
    ) -> frozenset[AquaGrabberStampKind]:
        """Wiki stamp kinds implied by a reconstructed run (not inbound XT)."""
        kinds: set[AquaGrabberStampKind] = set()
        white = self.pickup_count(run, AquaGrabberTreasure.WHITE_PEARL)
        black = self.pickup_count(run, AquaGrabberTreasure.BLACK_PEARL)
        grand = self.pickup_count(run, AquaGrabberTreasure.GRAND_PEARL)
        amethyst = self.pickup_count(run, AquaGrabberTreasure.AMETHYST)
        emerald = self.pickup_count(run, AquaGrabberTreasure.EMERALD)
        worm = self.pickup_count(run, AquaGrabberTreasure.WORM)
        fluffy = self.pickup_count(run, AquaGrabberTreasure.FLUFFY)
        mullet = self.pickup_count(run, AquaGrabberTreasure.MULLET)
        no_lives_lost = run.lives_lost == 0 and run.level_completed

        if run.spotted_squid:
            kinds.add(AquaGrabberStampKind.SQUID_SPOTTER)
        if run.pink_puffle:
            kinds.add(AquaGrabberStampKind.AQUA_PUFFLE)
        if run.bubble_caught and run.pink_puffle:
            kinds.add(AquaGrabberStampKind.BUBBLE_CATCH)

        if run.area is AquaGrabberArea.CLAM_WATERS:
            if run.level_completed and grand > 0:
                kinds.add(AquaGrabberStampKind.CLAM_SUCCESS)
            if no_lives_lost and grand > 0:
                kinds.add(AquaGrabberStampKind.CLAM_MASTER)
            if white >= self.white_pearl_count:
                kinds.add(AquaGrabberStampKind.PEARL_CAPTURE)
            if black > 0:
                kinds.add(AquaGrabberStampKind.CLAM_TREASURE)
            if (
                run.mission is AquaGrabberMission.COMPRESSED_AIR
                and run.level_completed
                and grand > 0
            ):
                kinds.add(AquaGrabberStampKind.CLAM_COMPRESS)
                if no_lives_lost:
                    kinds.add(AquaGrabberStampKind.CLAM_PRESSURE)
            if (
                run.mission is AquaGrabberMission.TIME_TRIAL
                and run.level_completed
                and grand > 0
            ):
                kinds.add(AquaGrabberStampKind.CLAM_TIMER)

        if run.area is AquaGrabberArea.SODA_SEAS:
            if run.level_completed and amethyst > 0:
                kinds.add(AquaGrabberStampKind.SODA_SUCCESS)
            if no_lives_lost and amethyst > 0:
                kinds.add(AquaGrabberStampKind.SODA_MASTER)
            if worm > 0:
                kinds.add(AquaGrabberStampKind.GET_THE_WORM)
            if fluffy > 0:
                kinds.add(AquaGrabberStampKind.GET_FLUFFY)
            if emerald > 0:
                kinds.add(AquaGrabberStampKind.SODA_TREASURE)
                kinds.add(AquaGrabberStampKind.CRABS_TREASURE)
            if mullet > 0:
                kinds.add(AquaGrabberStampKind.MULLET_CAPTURE)
            if (
                run.mission is AquaGrabberMission.COMPRESSED_AIR
                and run.level_completed
                and amethyst > 0
            ):
                kinds.add(AquaGrabberStampKind.SODA_COMPRESS)
                if no_lives_lost:
                    kinds.add(AquaGrabberStampKind.SODA_PRESSURE)
            if (
                run.mission is AquaGrabberMission.TIME_TRIAL
                and run.level_completed
                and amethyst > 0
            ):
                kinds.add(AquaGrabberStampKind.SODA_TIMER)

        return frozenset(kinds)

    def stamp_ids_for_kinds(
        self,
        kinds: Sequence[AquaGrabberStampKind] | frozenset[AquaGrabberStampKind],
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
        owned_all = int(total_stamps) if total_stamps is not None else len(owned_stamp_ids)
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
    ) -> AquaGrabberSettle:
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
        return AquaGrabberSettle(
            score=score,
            coins=coins,
            doubled=doubled,
            stamp_info=stamp_info,
        )


AQUA_GRABBER_RULES = AquaGrabberRules()

AQUA_GRABBER = MiniGameDefinition(
    key="aqua",
    name="Aqua Grabber",
    room_ext_id=AQUA_GRABBER_ROOM_EXT_ID,
    score_mode=ScoreCreditMode.DIVIDE_BY_TEN,
    rules_key=SoloGameRulesKey.AQUA_GRABBER.value,
    stamp_ids=AQUA_GRABBER_STAMP_IDS,
)

__all__ = [
    "AQUA_GRABBER",
    "AQUA_GRABBER_BARREL_COUNT",
    "AQUA_GRABBER_CLAM_TIME_TRIAL_SECONDS",
    "AQUA_GRABBER_MAX_CLIENT_SCORE",
    "AQUA_GRABBER_MAX_CRAB_GOLD_GRABS",
    "AQUA_GRABBER_MAX_LIVES",
    "AQUA_GRABBER_ROOM_EXT_ID",
    "AQUA_GRABBER_RULES",
    "AQUA_GRABBER_SODA_TIME_TRIAL_SECONDS",
    "AQUA_GRABBER_STAMP_GROUP_ID",
    "AQUA_GRABBER_STAMP_IDS",
    "AQUA_GRABBER_STAMP_KIND_IDS",
    "AQUA_GRABBER_STARTING_LIVES",
    "AQUA_GRABBER_TREASURE_COINS",
    "AQUA_GRABBER_WHITE_PEARL_COUNT",
    "AquaGrabberPickup",
    "AquaGrabberRules",
    "AquaGrabberRunSummary",
    "AquaGrabberSettle",
    "GameEndStampInfo",
]
