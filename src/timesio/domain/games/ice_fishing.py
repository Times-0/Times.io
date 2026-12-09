"""Ice Fishing (room 904) — solo score / rules / stamps surface.

Clean-room (Apache-2.0): Timeline solo ``zo`` settle + Club Penguin wiki
gameplay as primary (wiki verifies Timeline); MIT Houdini ``zo`` stamp
end-screen shape secondary. No GPL Timeline source pasted.

Timeline solo settle is ``round(score / 10)`` with all-group stamp double.
Wiki catch values (4 / 8 / 100 coins) encode as ``coins * divisor`` on the
client score (same pattern as Bean Counters completion bonus). Catalog
``stamp_group_id`` 52 binds Disney stamp crumbs 372–390.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field

from timesio.domain.game_session import MiniGameDefinition, ScoreCreditMode
from timesio.domain.games.end_stamp import GameEndStampInfo
from timesio.domain.match import DEFAULT_MAX_SETTLE_COINS, DEFAULT_SCORE_COIN_DIVISOR
from timesio.enums import (
    IceFishingCatch,
    IceFishingHazard,
    IceFishingStampKind,
    MatchFailureKind,
    SoloGameRulesKey,
)
from timesio.errors import MatchError
from timesio.protocol.adapters.stamp import stamps_pipe_string

ICE_FISHING_ROOM_EXT_ID = 904
ICE_FISHING_YELLOW_FISH_COINS = 4  # wiki post-2007 table
ICE_FISHING_GRAY_FISH_COINS = 8
ICE_FISHING_MULLET_BONUS_COINS = 100
ICE_FISHING_STARTING_WORMS = 3
ICE_FISHING_MAX_FISH = 64
ICE_FISHING_MULLET_AFTER_FISH = 60
ICE_FISHING_JELLYFISH_FROM_FISH = 5
ICE_FISHING_SHARK_FROM_FISH = 19
ICE_FISHING_CRAB_FROM_FISH = 37
ICE_FISHING_FISHTASTIC_STREAK = 15
ICE_FISHING_AFISHIONADO_STREAK = 45
ICE_FISHING_GRAY_GOODIES_COUNT = 15
ICE_FISHING_FLY_FISHER_FISH = 63
ICE_FISHING_FLY_FISHER_SECONDS = 300
# Soft anti-cheat ceiling for client-reported score (÷10 → coins).
ICE_FISHING_MAX_CLIENT_SCORE = 500_000

# CP games ``stamp_group_id`` 52 + public stamp crumbs.
ICE_FISHING_STAMP_IDS: tuple[int, ...] = (
    372,
    374,
    376,
    378,
    380,
    382,
    384,
    386,
    388,
    390,
)

ICE_FISHING_STAMP_KIND_IDS: dict[IceFishingStampKind, int] = {
    IceFishingStampKind.SNACK_ATTACK: 372,
    IceFishingStampKind.SHOCK_KING: 374,
    IceFishingStampKind.FISHTASTIC: 376,
    IceFishingStampKind.WORM_WIN: 378,
    IceFishingStampKind.CRAB_CUTS: 380,
    IceFishingStampKind.AFISHIONADO: 382,
    IceFishingStampKind.GRAY_GOODIES: 384,
    IceFishingStampKind.PRIZE_MULLET: 386,
    IceFishingStampKind.FLY_FISHER: 388,
    IceFishingStampKind.ACE_ANGLER: 390,
}


@dataclass(frozen=True, slots=True)
class IceFishingRunSummary:
    """Server-side reconstruction helpers for wiki scoring (not inbound XT)."""

    yellow_fish: int = 0
    gray_fish: int = 0
    mullet_caught: bool = False
    worms_lost: int = 0
    worms_gained: int = 0  # cans; do not erase a prior loss for Worm Win
    jellyfish_shocks: int = 0
    crab_cuts: int = 0
    fed_fish_to_shark: bool = False
    mistake_free_streak: int = 0
    finished: bool = False
    flashing_lure_equipped: bool = False
    elapsed_seconds: int | None = None


@dataclass(frozen=True, slots=True)
class IceFishingSettle:
    """Coins after Timeline ÷10 credit (+ optional all-stamps double) and stamp fields."""

    score: int
    coins: int
    doubled: bool
    stamp_info: GameEndStampInfo


@dataclass(frozen=True, slots=True)
class IceFishingRules:
    """Authoritative Ice Fishing scoring + stamp end-screen surface."""

    rules_key: SoloGameRulesKey = SoloGameRulesKey.ICE_FISHING
    room_ext_id: int = ICE_FISHING_ROOM_EXT_ID
    yellow_fish_coins: int = ICE_FISHING_YELLOW_FISH_COINS
    gray_fish_coins: int = ICE_FISHING_GRAY_FISH_COINS
    mullet_bonus_coins: int = ICE_FISHING_MULLET_BONUS_COINS
    starting_worms: int = ICE_FISHING_STARTING_WORMS
    max_fish: int = ICE_FISHING_MAX_FISH
    mullet_after_fish: int = ICE_FISHING_MULLET_AFTER_FISH
    jellyfish_from_fish: int = ICE_FISHING_JELLYFISH_FROM_FISH
    shark_from_fish: int = ICE_FISHING_SHARK_FROM_FISH
    crab_from_fish: int = ICE_FISHING_CRAB_FROM_FISH
    fishtastic_streak: int = ICE_FISHING_FISHTASTIC_STREAK
    afishionado_streak: int = ICE_FISHING_AFISHIONADO_STREAK
    gray_goodies_count: int = ICE_FISHING_GRAY_GOODIES_COUNT
    fly_fisher_fish: int = ICE_FISHING_FLY_FISHER_FISH
    fly_fisher_seconds: int = ICE_FISHING_FLY_FISHER_SECONDS
    score_divisor: int = DEFAULT_SCORE_COIN_DIVISOR
    max_client_score: int = ICE_FISHING_MAX_CLIENT_SCORE
    max_coins: int = DEFAULT_MAX_SETTLE_COINS
    stamp_ids: tuple[int, ...] = ICE_FISHING_STAMP_IDS
    stamp_kind_ids: Mapping[IceFishingStampKind, int] = field(
        default_factory=lambda: dict(ICE_FISHING_STAMP_KIND_IDS)
    )

    def coins_for_catch(self, catch: IceFishingCatch) -> int:
        match catch:
            case IceFishingCatch.YELLOW_FISH:
                return self.yellow_fish_coins
            case IceFishingCatch.GRAY_FISH:
                return self.gray_fish_coins
            case IceFishingCatch.MULLET:
                return self.mullet_bonus_coins

    def fish_caught(self, run: IceFishingRunSummary) -> int:
        return int(run.yellow_fish) + int(run.gray_fish)

    def hazards_for_fish_caught(self, fish_caught: int) -> frozenset[IceFishingHazard]:
        if fish_caught < 0:
            raise ValueError("Ice Fishing fish_caught must be ≥ 0")
        hazards: set[IceFishingHazard] = {
            IceFishingHazard.BARREL,
            IceFishingHazard.BOOT,
        }
        if fish_caught >= self.jellyfish_from_fish:
            hazards.add(IceFishingHazard.JELLYFISH)
        if fish_caught >= self.shark_from_fish:
            hazards.add(IceFishingHazard.SHARK)
        if fish_caught >= self.crab_from_fish:
            hazards.add(IceFishingHazard.CRAB)
        return frozenset(hazards)

    def mullet_available(self, fish_caught: int) -> bool:
        return fish_caught >= self.mullet_after_fish

    def gray_fish_available(self, *, flashing_lure_equipped: bool) -> bool:
        return flashing_lure_equipped

    def client_score_for_run(self, run: IceFishingRunSummary) -> int:
        """Compose client score so Timeline ``round(score / 10)`` yields wiki coins."""
        if run.yellow_fish < 0 or run.gray_fish < 0:
            raise MatchError(MatchFailureKind.SCORE_REJECTED)
        if run.gray_fish > 0 and not run.flashing_lure_equipped:
            raise MatchError(MatchFailureKind.SCORE_REJECTED)
        total_fish = self.fish_caught(run)
        if total_fish > self.max_fish:
            raise MatchError(MatchFailureKind.SCORE_REJECTED)
        coins = (
            int(run.yellow_fish) * self.yellow_fish_coins
            + int(run.gray_fish) * self.gray_fish_coins
        )
        if run.mullet_caught:
            if not self.mullet_available(total_fish):
                raise MatchError(MatchFailureKind.SCORE_REJECTED)
            coins += self.mullet_bonus_coins
        return coins * self.score_divisor

    def stamp_kinds_for_run(
        self,
        run: IceFishingRunSummary,
    ) -> frozenset[IceFishingStampKind]:
        kinds: set[IceFishingStampKind] = set()
        fish = self.fish_caught(run)
        if run.fed_fish_to_shark:
            kinds.add(IceFishingStampKind.SNACK_ATTACK)
        if run.finished and run.jellyfish_shocks >= 3:
            kinds.add(IceFishingStampKind.SHOCK_KING)
        if run.mistake_free_streak >= self.fishtastic_streak:
            kinds.add(IceFishingStampKind.FISHTASTIC)
        if run.finished and run.worms_lost == 0:
            kinds.add(IceFishingStampKind.WORM_WIN)
        if run.finished and run.crab_cuts >= 3:
            kinds.add(IceFishingStampKind.CRAB_CUTS)
        if run.mistake_free_streak >= self.afishionado_streak:
            kinds.add(IceFishingStampKind.AFISHIONADO)
        if run.gray_fish >= self.gray_goodies_count:
            kinds.add(IceFishingStampKind.GRAY_GOODIES)
        if (
            fish >= self.fly_fisher_fish
            and run.elapsed_seconds is not None
            and run.elapsed_seconds < self.fly_fisher_seconds
        ):
            kinds.add(IceFishingStampKind.FLY_FISHER)
        if run.mullet_caught:
            kinds.add(IceFishingStampKind.PRIZE_MULLET)
        if (
            run.gray_fish >= self.gray_goodies_count
            and run.mullet_caught
            and run.worms_lost == 0
        ):
            kinds.add(IceFishingStampKind.ACE_ANGLER)
        return frozenset(kinds)

    def stamp_ids_for_kinds(
        self,
        kinds: Sequence[IceFishingStampKind] | frozenset[IceFishingStampKind],
    ) -> tuple[int, ...]:
        mapping = self.stamp_kind_ids
        return tuple(sorted({mapping[kind] for kind in kinds if kind in mapping}))

    def coins_for_score(self, score: int) -> int:
        """Timeline solo settle: ``round(score / 10)``; reject over cap."""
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
    ) -> IceFishingSettle:
        coins = self.coins_for_score(score)
        doubled = self.all_stamps_owned(owned_stamp_ids)
        if doubled:
            coins *= 2
            if coins > self.max_coins:
                raise MatchError(MatchFailureKind.SCORE_REJECTED)
        return IceFishingSettle(
            score=score,
            coins=coins,
            doubled=doubled,
            stamp_info=self.game_end_stamp_info(
                owned_stamp_ids=owned_stamp_ids,
                recent_stamp_ids=recent_stamp_ids,
                total_stamps=total_stamps,
            ),
        )


ICE_FISHING_RULES = IceFishingRules()

ICE_FISHING = MiniGameDefinition(
    key="fish",
    name="Ice Fishing",
    room_ext_id=ICE_FISHING_ROOM_EXT_ID,
    score_mode=ScoreCreditMode.DIVIDE_BY_TEN,
    rules_key=SoloGameRulesKey.ICE_FISHING.value,
    stamp_ids=ICE_FISHING_STAMP_IDS,
)

__all__ = [
    "ICE_FISHING",
    "ICE_FISHING_AFISHIONADO_STREAK",
    "ICE_FISHING_CRAB_FROM_FISH",
    "ICE_FISHING_FISHTASTIC_STREAK",
    "ICE_FISHING_FLY_FISHER_FISH",
    "ICE_FISHING_FLY_FISHER_SECONDS",
    "ICE_FISHING_GRAY_FISH_COINS",
    "ICE_FISHING_GRAY_GOODIES_COUNT",
    "ICE_FISHING_JELLYFISH_FROM_FISH",
    "ICE_FISHING_MAX_CLIENT_SCORE",
    "ICE_FISHING_MAX_FISH",
    "ICE_FISHING_MULLET_AFTER_FISH",
    "ICE_FISHING_MULLET_BONUS_COINS",
    "ICE_FISHING_ROOM_EXT_ID",
    "ICE_FISHING_RULES",
    "ICE_FISHING_SHARK_FROM_FISH",
    "ICE_FISHING_STARTING_WORMS",
    "ICE_FISHING_STAMP_IDS",
    "ICE_FISHING_STAMP_KIND_IDS",
    "ICE_FISHING_YELLOW_FISH_COINS",
    "GameEndStampInfo",
    "IceFishingCatch",
    "IceFishingHazard",
    "IceFishingRules",
    "IceFishingRunSummary",
    "IceFishingSettle",
]
