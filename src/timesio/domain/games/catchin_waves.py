"""Catchin' Waves (room 912) — solo score / rules / stamps surface.

Clean-room (Apache-2.0): Timeline solo ``zo`` settle + Club Penguin wiki
gameplay/scoring as primary (wiki verifies Timeline); MIT Houdini ``zo`` stamp
end-screen field shape secondary. No GPL Timeline source copied.

Timeline ``handleGameOver`` credits ``round(score / 10)`` for solo ``Game``
rooms (including 912) and doubles when the room stamp group is complete.
Timeline crumbs bind Catchin' Waves ``stamp_group_id`` **15** (Disney ids
93–114). Houdini lists 912 in ``default_score_games`` (RAW) — Times.io follows
**Timeline** primary, not Houdini RAW. Shared arcade session spine keeps the
end-screen until ``z#lz``; ``zo`` stamp fields use :class:`GameEndStampInfo`.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from types import MappingProxyType

from timesio.domain.game_session import MiniGameDefinition, ScoreCreditMode
from timesio.domain.games.end_stamp import GameEndStampInfo
from timesio.domain.match import DEFAULT_MAX_SETTLE_COINS, DEFAULT_SCORE_COIN_DIVISOR
from timesio.enums import (
    CatchinWavesMode,
    CatchinWavesStampKind,
    CatchinWavesTrick,
    MatchFailureKind,
    SoloGameRulesKey,
)
from timesio.errors import MatchError
from timesio.protocol.adapters.stamp import stamps_pipe_string

CATCHIN_WAVES_ROOM_EXT_ID = 912
CATCHIN_WAVES_STAMP_GROUP_ID = 15
CATCHIN_WAVES_STARTING_LIVES = 3  # board + two spares (Help Force)
CATCHIN_WAVES_MAX_LIVES = 3
CATCHIN_WAVES_TRICK_STAR_COUNT = 13
CATCHIN_WAVES_EASY_FLIP = 1
CATCHIN_WAVES_FLIP_STAR = 3
CATCHIN_WAVES_MAX_FLIPS = 10
CATCHIN_WAVES_EASY_SPIN = 3
CATCHIN_WAVES_SUPER_SPIN = 7
CATCHIN_WAVES_MAX_SPIN = 10
CATCHIN_WAVES_EASY_JUMP_HEIGHT = 8  # penguin units
CATCHIN_WAVES_HIGH_JUMP_HEIGHT = 20
CATCHIN_WAVES_EASY_COMBO = 100
CATCHIN_WAVES_SUPER_GRIND_COMBO = 700
CATCHIN_WAVES_MAX_GRIND_COMBO = 1200
CATCHIN_WAVES_SUPER_TUBE_COMBO = 1000
CATCHIN_WAVES_MAX_TUBE_COMBO = 5000
CATCHIN_WAVES_SURVIVAL_SHARK_POINTS = 20_000
CATCHIN_WAVES_SURVIVAL_BONUS_COINS = 500  # Help Force / wiki prize
CATCHIN_WAVES_PUFFLE_JUMP_POINTS = 3  # wiki: up to 3 pts per jump with red puffle
# Soft anti-cheat: Help Force ~3000 coins / Silver board; survival ~25k points.
CATCHIN_WAVES_MAX_CLIENT_SCORE = 100_000

_FLIP_TRICKS = frozenset({CatchinWavesTrick.FRONTFLIP, CatchinWavesTrick.BACKFLIP})

# Help Force: single-key 10 / two-key 20; duration tricks use floors (+ hold_bonus).
_CATCHIN_WAVES_TRICK_POINTS: dict[CatchinWavesTrick, int] = {
    CatchinWavesTrick.AERIAL_UP: 10,
    CatchinWavesTrick.AERIAL_DOWN: 10,
    CatchinWavesTrick.AERIAL_LEFT: 10,
    CatchinWavesTrick.AERIAL_RIGHT: 10,
    CatchinWavesTrick.ICEBREAKER: 20,
    CatchinWavesTrick.COASTAL_KICK: 20,
    CatchinWavesTrick.BLENDER: 20,
    CatchinWavesTrick.LAZY_WAVE: 20,
    CatchinWavesTrick.BACKSTAND: 20,
    CatchinWavesTrick.SURF_FEVER: 20,
    CatchinWavesTrick.FRONTFLIP: 30,
    CatchinWavesTrick.BACKFLIP: 30,
    CatchinWavesTrick.GRIND: 20,
    CatchinWavesTrick.TUBE: 20,
    CatchinWavesTrick.SPIN: 20,
}
CATCHIN_WAVES_TRICK_POINTS: Mapping[CatchinWavesTrick, int] = MappingProxyType(
    _CATCHIN_WAVES_TRICK_POINTS
)

# Timeline stamps.json group 15 (Disney Catchin' Waves).
CATCHIN_WAVES_STAMP_KIND_IDS: Mapping[CatchinWavesStampKind, int] = MappingProxyType(
    {
        CatchinWavesStampKind.FIRST_TRICK: 93,
        CatchinWavesStampKind.PUFFLE_SURFIN: 94,
        CatchinWavesStampKind.EASY_FLIP: 95,
        CatchinWavesStampKind.EASY_TUBE: 96,
        CatchinWavesStampKind.EASY_GRIND: 97,
        CatchinWavesStampKind.GRADUATE: 98,
        CatchinWavesStampKind.TRICK_STAR: 99,
        CatchinWavesStampKind.PODIUM_PUFFLE: 100,
        CatchinWavesStampKind.FLIP_STAR: 101,
        CatchinWavesStampKind.EASY_JUMP: 102,
        CatchinWavesStampKind.SUPER_TUBE: 103,
        CatchinWavesStampKind.EASY_SPIN: 104,
        CatchinWavesStampKind.SUPER_SPIN: 105,
        CatchinWavesStampKind.SUPER_GRIND: 106,
        CatchinWavesStampKind.MAX_GRIND: 107,
        CatchinWavesStampKind.FIRST_PLACE: 108,
        CatchinWavesStampKind.MAX_FLIPS: 109,
        CatchinWavesStampKind.HIGH_JUMP: 110,
        CatchinWavesStampKind.MAX_TUBE: 111,
        CatchinWavesStampKind.MAX_SPIN: 112,
        CatchinWavesStampKind.SHARK: 113,
        CatchinWavesStampKind.SURVIVOR: 114,
    }
)

CATCHIN_WAVES_STAMP_IDS: tuple[int, ...] = tuple(sorted(CATCHIN_WAVES_STAMP_KIND_IDS.values()))


@dataclass(frozen=True, slots=True)
class CatchinWavesTrickEvent:
    """One trick / combo slice for wiki point reconstruction (not inbound XT)."""

    trick: CatchinWavesTrick
    hold_bonus: int = 0  # duration above floor for grind / tube / flip / spin
    spin_count: int = 0  # spins in this aerial (Easy/Super/Max Spin)
    crashed: bool = False


@dataclass(frozen=True, slots=True)
class CatchinWavesRunSummary:
    """Server-side reconstruction helpers for wiki scoring (not inbound XT)."""

    mode: CatchinWavesMode = CatchinWavesMode.FREESTYLE
    tricks: tuple[CatchinWavesTrickEvent, ...] = ()
    lives_remaining: int = CATCHIN_WAVES_STARTING_LIVES
    max_jump_height: int = 0  # penguin units
    max_grind_combo: int = 0
    max_tube_combo: int = 0
    max_spin_count: int = 0
    flip_count: int = 0
    competition_place: int | None = None  # 1 / 2 / 3
    red_puffle: bool = False
    puffle_jump_bonus_points: int = 0
    lesson_finished: bool = False
    spotted_shark: bool = False
    survival_completed: bool = False
    # Survival distance points (Help Force: 20_000 → 2000 coins before prize).
    survival_distance_points: int = 0
    # Override: treat as the client ``zo`` score (points).
    settle_score: int | None = None


@dataclass(frozen=True, slots=True)
class CatchinWavesSettle:
    """Coins after ÷10 credit (+ optional all-stamps double) and stamp fields."""

    score: int
    coins: int
    doubled: bool
    stamp_info: GameEndStampInfo


@dataclass(frozen=True, slots=True)
class CatchinWavesRules:
    """Authoritative Catchin' Waves scoring + stamp end-screen surface."""

    rules_key: SoloGameRulesKey = SoloGameRulesKey.CATCHIN_WAVES
    room_ext_id: int = CATCHIN_WAVES_ROOM_EXT_ID
    stamp_group_id: int = CATCHIN_WAVES_STAMP_GROUP_ID
    starting_lives: int = CATCHIN_WAVES_STARTING_LIVES
    max_lives: int = CATCHIN_WAVES_MAX_LIVES
    score_divisor: int = DEFAULT_SCORE_COIN_DIVISOR
    max_client_score: int = CATCHIN_WAVES_MAX_CLIENT_SCORE
    max_coins: int = DEFAULT_MAX_SETTLE_COINS
    stamp_ids: tuple[int, ...] = CATCHIN_WAVES_STAMP_IDS
    stamp_kind_ids: Mapping[CatchinWavesStampKind, int] | None = CATCHIN_WAVES_STAMP_KIND_IDS

    def base_points_for_trick(self, trick: CatchinWavesTrick) -> int:
        return int(CATCHIN_WAVES_TRICK_POINTS[trick])

    def points_for_events(self, events: Sequence[CatchinWavesTrickEvent]) -> int:
        """Sum Help Force / wiki trick floors + duration bonuses."""
        total = 0
        for event in events:
            if event.crashed:
                continue
            if event.hold_bonus < 0 or event.spin_count < 0:
                raise MatchError(MatchFailureKind.SCORE_REJECTED)
            total += self.base_points_for_trick(event.trick) + int(event.hold_bonus)
        return total

    def survival_bonus_points(self, run: CatchinWavesRunSummary) -> int:
        if not run.survival_completed:
            return 0
        return CATCHIN_WAVES_SURVIVAL_BONUS_COINS * self.score_divisor

    def points_for_run(self, run: CatchinWavesRunSummary) -> int:
        if run.puffle_jump_bonus_points < 0:
            raise MatchError(MatchFailureKind.SCORE_REJECTED)
        if run.survival_distance_points < 0:
            raise MatchError(MatchFailureKind.SCORE_REJECTED)
        if run.max_jump_height < 0 or run.flip_count < 0:
            raise MatchError(MatchFailureKind.SCORE_REJECTED)
        if run.max_grind_combo < 0 or run.max_tube_combo < 0:
            raise MatchError(MatchFailureKind.SCORE_REJECTED)
        if run.max_spin_count < 0:
            raise MatchError(MatchFailureKind.SCORE_REJECTED)
        if run.competition_place is not None and run.competition_place not in (1, 2, 3):
            raise MatchError(MatchFailureKind.SCORE_REJECTED)
        return (
            self.points_for_events(run.tricks)
            + int(run.puffle_jump_bonus_points)
            + int(run.survival_distance_points)
            + self.survival_bonus_points(run)
        )

    def client_score_for_run(self, run: CatchinWavesRunSummary) -> int:
        """Client-reported ``zo`` score (points; Timeline ÷10 → coins)."""
        if run.settle_score is not None:
            if run.settle_score < 0:
                raise MatchError(MatchFailureKind.SCORE_REJECTED)
            return int(run.settle_score)
        return self.points_for_run(run)

    def distinct_tricks(
        self,
        events: Sequence[CatchinWavesTrickEvent],
    ) -> frozenset[CatchinWavesTrick]:
        return frozenset(event.trick for event in events if not event.crashed)

    def flip_count(self, run: CatchinWavesRunSummary) -> int:
        if run.flip_count:
            return int(run.flip_count)
        return sum(1 for event in run.tricks if not event.crashed and event.trick in _FLIP_TRICKS)

    def max_spin_count(self, run: CatchinWavesRunSummary) -> int:
        if run.max_spin_count:
            return int(run.max_spin_count)
        spins = [
            int(event.spin_count)
            for event in run.tricks
            if not event.crashed and event.trick is CatchinWavesTrick.SPIN
        ]
        return max(spins, default=0)

    def stamp_kinds_for_run(
        self,
        run: CatchinWavesRunSummary,
    ) -> frozenset[CatchinWavesStampKind]:
        """Wiki stamp kinds implied by a reconstructed run (not inbound XT)."""
        kinds: set[CatchinWavesStampKind] = set()
        distinct = self.distinct_tricks(run.tricks)
        flips = self.flip_count(run)
        spins = self.max_spin_count(run)

        if distinct:
            kinds.add(CatchinWavesStampKind.FIRST_TRICK)
        if run.mode is CatchinWavesMode.SURF_LESSON and run.red_puffle and run.lesson_finished:
            kinds.add(CatchinWavesStampKind.PUFFLE_SURFIN)
        if flips >= CATCHIN_WAVES_EASY_FLIP:
            kinds.add(CatchinWavesStampKind.EASY_FLIP)
        if run.max_tube_combo >= CATCHIN_WAVES_EASY_COMBO:
            kinds.add(CatchinWavesStampKind.EASY_TUBE)
        if run.max_grind_combo >= CATCHIN_WAVES_EASY_COMBO:
            kinds.add(CatchinWavesStampKind.EASY_GRIND)
        if run.mode is CatchinWavesMode.SURF_LESSON and run.lesson_finished:
            kinds.add(CatchinWavesStampKind.GRADUATE)
        if len(distinct) >= CATCHIN_WAVES_TRICK_STAR_COUNT:
            kinds.add(CatchinWavesStampKind.TRICK_STAR)
        if (
            run.mode is CatchinWavesMode.COMPETITION
            and run.competition_place in (1, 2, 3)
            and run.red_puffle
        ):
            kinds.add(CatchinWavesStampKind.PODIUM_PUFFLE)
        if flips >= CATCHIN_WAVES_FLIP_STAR:
            kinds.add(CatchinWavesStampKind.FLIP_STAR)
        if run.max_jump_height >= CATCHIN_WAVES_EASY_JUMP_HEIGHT:
            kinds.add(CatchinWavesStampKind.EASY_JUMP)
        if run.max_tube_combo >= CATCHIN_WAVES_SUPER_TUBE_COMBO:
            kinds.add(CatchinWavesStampKind.SUPER_TUBE)
        if spins >= CATCHIN_WAVES_EASY_SPIN:
            kinds.add(CatchinWavesStampKind.EASY_SPIN)
        if spins >= CATCHIN_WAVES_SUPER_SPIN:
            kinds.add(CatchinWavesStampKind.SUPER_SPIN)
        if run.max_grind_combo >= CATCHIN_WAVES_SUPER_GRIND_COMBO:
            kinds.add(CatchinWavesStampKind.SUPER_GRIND)
        if run.max_grind_combo >= CATCHIN_WAVES_MAX_GRIND_COMBO:
            kinds.add(CatchinWavesStampKind.MAX_GRIND)
        if run.mode is CatchinWavesMode.COMPETITION and run.competition_place == 1:
            kinds.add(CatchinWavesStampKind.FIRST_PLACE)
        if flips >= CATCHIN_WAVES_MAX_FLIPS:
            kinds.add(CatchinWavesStampKind.MAX_FLIPS)
        if run.max_jump_height >= CATCHIN_WAVES_HIGH_JUMP_HEIGHT:
            kinds.add(CatchinWavesStampKind.HIGH_JUMP)
        if run.max_tube_combo >= CATCHIN_WAVES_MAX_TUBE_COMBO:
            kinds.add(CatchinWavesStampKind.MAX_TUBE)
        if spins >= CATCHIN_WAVES_MAX_SPIN:
            kinds.add(CatchinWavesStampKind.MAX_SPIN)
        if (
            run.spotted_shark
            or run.survival_distance_points >= CATCHIN_WAVES_SURVIVAL_SHARK_POINTS
            or run.survival_completed
        ):
            kinds.add(CatchinWavesStampKind.SHARK)
        if run.survival_completed:
            kinds.add(CatchinWavesStampKind.SURVIVOR)
        return frozenset(kinds)

    def stamp_ids_for_kinds(
        self,
        kinds: Sequence[CatchinWavesStampKind] | frozenset[CatchinWavesStampKind],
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
        owned_in_group = sorted(stamp_id for stamp_id in owned_stamp_ids if stamp_id in group)
        recent_in_group = [stamp_id for stamp_id in recent_stamp_ids if stamp_id in group]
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
    ) -> CatchinWavesSettle:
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
        return CatchinWavesSettle(
            score=score,
            coins=coins,
            doubled=doubled,
            stamp_info=stamp_info,
        )


CATCHIN_WAVES_RULES = CatchinWavesRules()

CATCHIN_WAVES = MiniGameDefinition(
    key="waves",
    name="Catchin' Waves",
    room_ext_id=CATCHIN_WAVES_ROOM_EXT_ID,
    score_mode=ScoreCreditMode.DIVIDE_BY_TEN,
    rules_key=SoloGameRulesKey.CATCHIN_WAVES.value,
    stamp_ids=CATCHIN_WAVES_STAMP_IDS,
)

__all__ = [
    "CATCHIN_WAVES",
    "CATCHIN_WAVES_EASY_COMBO",
    "CATCHIN_WAVES_EASY_FLIP",
    "CATCHIN_WAVES_EASY_JUMP_HEIGHT",
    "CATCHIN_WAVES_EASY_SPIN",
    "CATCHIN_WAVES_FLIP_STAR",
    "CATCHIN_WAVES_HIGH_JUMP_HEIGHT",
    "CATCHIN_WAVES_MAX_CLIENT_SCORE",
    "CATCHIN_WAVES_MAX_FLIPS",
    "CATCHIN_WAVES_MAX_GRIND_COMBO",
    "CATCHIN_WAVES_MAX_LIVES",
    "CATCHIN_WAVES_MAX_SPIN",
    "CATCHIN_WAVES_MAX_TUBE_COMBO",
    "CATCHIN_WAVES_PUFFLE_JUMP_POINTS",
    "CATCHIN_WAVES_ROOM_EXT_ID",
    "CATCHIN_WAVES_RULES",
    "CATCHIN_WAVES_STARTING_LIVES",
    "CATCHIN_WAVES_STAMP_GROUP_ID",
    "CATCHIN_WAVES_STAMP_IDS",
    "CATCHIN_WAVES_STAMP_KIND_IDS",
    "CATCHIN_WAVES_SUPER_GRIND_COMBO",
    "CATCHIN_WAVES_SUPER_SPIN",
    "CATCHIN_WAVES_SUPER_TUBE_COMBO",
    "CATCHIN_WAVES_SURVIVAL_BONUS_COINS",
    "CATCHIN_WAVES_SURVIVAL_SHARK_POINTS",
    "CATCHIN_WAVES_TRICK_POINTS",
    "CATCHIN_WAVES_TRICK_STAR_COUNT",
    "CatchinWavesRules",
    "CatchinWavesRunSummary",
    "CatchinWavesSettle",
    "CatchinWavesTrickEvent",
    "GameEndStampInfo",
]
