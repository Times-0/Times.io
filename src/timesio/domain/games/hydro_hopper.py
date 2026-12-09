"""Hydro-Hopper (room 903) — solo score / rules / stamps surface.

Clean-room (Apache-2.0): Club Penguin wiki gameplay + scoring primary; MIT
Houdini ``default_score_games`` / ``zo`` stamp end-screen secondary. No GPL
Timeline source.

Classic Disney Club Penguin listed Hydro-Hopper as **no stamps**. Remake
stamp *kinds* are documented for catalog binding; the default title ships with
an empty ``stamp_ids`` group and still emits Houdini-shaped ``zo`` stamp
fields (empty recent / zero group totals).
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from enum import StrEnum

from timesio.domain.game_session import MiniGameDefinition, ScoreCreditMode
from timesio.domain.games.end_stamp import GameEndStampInfo
from timesio.domain.match import DEFAULT_MAX_SETTLE_COINS, DEFAULT_SCORE_COIN_DIVISOR
from timesio.enums import (
    HydroHopperCraft,
    HydroHopperStampKind,
    MatchFailureKind,
    SoloGameRulesKey,
)
from timesio.errors import MatchError
from timesio.protocol.adapters.stamp import stamps_pipe_string

HYDRO_HOPPER_ROOM_EXT_ID = 903
HYDRO_HOPPER_DODGE_POINTS = 1
HYDRO_HOPPER_JUMP_POINTS = 10
HYDRO_HOPPER_WAKEBOARD_JUMP_POINTS = 20  # remake; classic wakeboard was aesthetic
HYDRO_HOPPER_STARTING_LIVES = 3
HYDRO_HOPPER_MAX_LIVES = 3
HYDRO_HOPPER_LIFE_RING_FROM_LEVEL = 2
HYDRO_HOPPER_BUOY_FROM_LEVEL = 2
HYDRO_HOPPER_MASTER_LEVEL = 16
# Soft anti-cheat ceiling for client-reported score (public high scores ~25k).
HYDRO_HOPPER_MAX_CLIENT_SCORE = 500_000


class HydroHopperObstacle(StrEnum):
    """Water hazards by unlock / behavior (wiki Dock course)."""

    WOOD_LOG = "wood_log"
    PERISCOPE = "periscope"
    MESSAGE_BOTTLE = "message_bottle"
    ICEBERG = "iceberg"
    BEACH_BALL = "beach_ball"
    FROG_LILYPAD = "frog_lilypad"
    BUOY = "buoy"  # from level 2 — gray buoy cannot be jumped
    SHARK_FIN = "shark_fin"  # moving
    DUCK = "duck"  # moving; can change direction


@dataclass(frozen=True, slots=True)
class HydroHopperRunSummary:
    """Server-side reconstruction helpers for wiki scoring (not inbound XT)."""

    obstacles_dodged: int = 0
    obstacles_jumped: int = 0
    levels_reached: int = 1
    lives_remaining: int = HYDRO_HOPPER_STARTING_LIVES
    life_rings_collected: int = 0
    lost_a_life: bool = False
    jumped_at_all: bool = False
    max_jump_combo: int = 0
    recovered_zero_to_three: bool = False
    craft: HydroHopperCraft = HydroHopperCraft.INNER_TUBE


@dataclass(frozen=True, slots=True)
class HydroHopperSettle:
    """Coins after score credit (+ optional all-stamps double) and stamp fields."""

    score: int
    coins: int
    doubled: bool
    stamp_info: GameEndStampInfo


@dataclass(frozen=True, slots=True)
class HydroHopperRules:
    """Authoritative Hydro-Hopper scoring + stamp end-screen surface."""

    rules_key: SoloGameRulesKey = SoloGameRulesKey.HYDRO_HOPPER
    room_ext_id: int = HYDRO_HOPPER_ROOM_EXT_ID
    dodge_points: int = HYDRO_HOPPER_DODGE_POINTS
    jump_points: int = HYDRO_HOPPER_JUMP_POINTS
    wakeboard_jump_points: int = HYDRO_HOPPER_WAKEBOARD_JUMP_POINTS
    starting_lives: int = HYDRO_HOPPER_STARTING_LIVES
    max_lives: int = HYDRO_HOPPER_MAX_LIVES
    life_ring_from_level: int = HYDRO_HOPPER_LIFE_RING_FROM_LEVEL
    buoy_from_level: int = HYDRO_HOPPER_BUOY_FROM_LEVEL
    master_level: int = HYDRO_HOPPER_MASTER_LEVEL
    score_divisor: int = DEFAULT_SCORE_COIN_DIVISOR
    max_client_score: int = HYDRO_HOPPER_MAX_CLIENT_SCORE
    max_coins: int = DEFAULT_MAX_SETTLE_COINS
    # Classic Disney CP: empty. Remake catalogs may bind positive ids.
    stamp_ids: tuple[int, ...] = ()
    stamp_kind_ids: Mapping[HydroHopperStampKind, int] | None = None

    def jump_points_for_craft(self, craft: HydroHopperCraft) -> int:
        if craft is HydroHopperCraft.WAKEBOARD:
            return self.wakeboard_jump_points
        return self.jump_points

    def obstacles_for_level(self, level: int) -> frozenset[HydroHopperObstacle]:
        if level < 1:
            raise ValueError("Hydro-Hopper level must be ≥ 1")
        hazards: set[HydroHopperObstacle] = {
            HydroHopperObstacle.WOOD_LOG,
            HydroHopperObstacle.PERISCOPE,
            HydroHopperObstacle.MESSAGE_BOTTLE,
            HydroHopperObstacle.ICEBERG,
            HydroHopperObstacle.BEACH_BALL,
            HydroHopperObstacle.FROG_LILYPAD,
            HydroHopperObstacle.SHARK_FIN,
            HydroHopperObstacle.DUCK,
        }
        if level >= self.buoy_from_level:
            hazards.add(HydroHopperObstacle.BUOY)
        return frozenset(hazards)

    def can_jump(self, obstacle: HydroHopperObstacle) -> bool:
        """Gray buoys tip the tube even on a jump attempt (wiki)."""
        return obstacle is not HydroHopperObstacle.BUOY

    def life_rings_available(self, level: int) -> bool:
        return level >= self.life_ring_from_level

    def apply_life_ring(self, lives: int) -> int:
        if lives < 0 or lives > self.max_lives:
            raise MatchError(MatchFailureKind.SCORE_REJECTED)
        if lives >= self.max_lives:
            return self.max_lives
        return lives + 1

    def client_score_for_run(self, run: HydroHopperRunSummary) -> int:
        """Compose the client-reported score that maps through ÷10 → coins."""
        if run.obstacles_dodged < 0 or run.obstacles_jumped < 0:
            raise MatchError(MatchFailureKind.SCORE_REJECTED)
        jump = self.jump_points_for_craft(run.craft)
        return (
            int(run.obstacles_dodged) * self.dodge_points
            + int(run.obstacles_jumped) * jump
        )

    def stamp_kinds_for_run(
        self,
        run: HydroHopperRunSummary,
    ) -> frozenset[HydroHopperStampKind]:
        """Wiki remake stamp kinds implied by a reconstructed run (not inbound XT)."""
        kinds: set[HydroHopperStampKind] = set()
        score = self.client_score_for_run(run)
        if run.levels_reached >= 5:
            kinds.add(HydroHopperStampKind.NAUTICAL_NOVICE)
        if run.life_rings_collected >= 1:
            kinds.add(HydroHopperStampKind.SAFE_TRAVELS)
        if score >= 1000:
            kinds.add(HydroHopperStampKind.EASY_GLIDING)
        if run.max_jump_combo >= 3:
            kinds.add(HydroHopperStampKind.HYDRO_HURDLER)
        if run.levels_reached >= 10:
            kinds.add(HydroHopperStampKind.SKILLED_AT_SEA)
        if run.levels_reached >= 5 and not run.lost_a_life:
            kinds.add(HydroHopperStampKind.BALANCING_ACT)
        if run.max_jump_combo >= 5:
            kinds.add(HydroHopperStampKind.BUOY_BOUNCER)
        if run.recovered_zero_to_three:
            kinds.add(HydroHopperStampKind.CLOSE_CALL)
        if score >= 5000:
            kinds.add(HydroHopperStampKind.CRUISING_CHAMP)
        if run.levels_reached >= 5 and not run.jumped_at_all:
            kinds.add(HydroHopperStampKind.SMOOTH_SAILING)
        if run.levels_reached >= 10 and not run.lost_a_life:
            kinds.add(HydroHopperStampKind.GRAND_GLIDER)
        if run.levels_reached >= self.master_level:
            kinds.add(HydroHopperStampKind.MASTER_NAVIGATOR)
        return frozenset(kinds)

    def stamp_ids_for_kinds(
        self,
        kinds: Sequence[HydroHopperStampKind] | frozenset[HydroHopperStampKind],
    ) -> tuple[int, ...]:
        mapping = self.stamp_kind_ids or {}
        return tuple(sorted({mapping[kind] for kind in kinds if kind in mapping}))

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
    ) -> HydroHopperSettle:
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
        return HydroHopperSettle(
            score=score,
            coins=coins,
            doubled=doubled,
            stamp_info=stamp_info,
        )


HYDRO_HOPPER_RULES = HydroHopperRules()

HYDRO_HOPPER = MiniGameDefinition(
    key="hydro",
    name="Hydro-Hopper",
    room_ext_id=HYDRO_HOPPER_ROOM_EXT_ID,
    score_mode=ScoreCreditMode.DIVIDE_BY_TEN,
    rules_key=SoloGameRulesKey.HYDRO_HOPPER.value,
    stamp_ids=(),
)

__all__ = [
    "HYDRO_HOPPER",
    "HYDRO_HOPPER_BUOY_FROM_LEVEL",
    "HYDRO_HOPPER_DODGE_POINTS",
    "HYDRO_HOPPER_JUMP_POINTS",
    "HYDRO_HOPPER_LIFE_RING_FROM_LEVEL",
    "HYDRO_HOPPER_MASTER_LEVEL",
    "HYDRO_HOPPER_MAX_CLIENT_SCORE",
    "HYDRO_HOPPER_MAX_LIVES",
    "HYDRO_HOPPER_ROOM_EXT_ID",
    "HYDRO_HOPPER_RULES",
    "HYDRO_HOPPER_STARTING_LIVES",
    "HYDRO_HOPPER_WAKEBOARD_JUMP_POINTS",
    "GameEndStampInfo",
    "HydroHopperObstacle",
    "HydroHopperRules",
    "HydroHopperRunSummary",
    "HydroHopperSettle",
]
