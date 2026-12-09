"""Thin Ice (room 909) — solo score / rules / stamps surface.

Clean-room (Apache-2.0): Timeline solo ``zo`` settle + Club Penguin wiki
gameplay/scoring as primary (wiki verifies Timeline); MIT Houdini ``zo`` stamp
end-screen field shape secondary. No GPL Timeline source copied.

Timeline ``handleGameOver`` credits ``round(score / 10)`` for solo ``Game``
rooms (including 909) and doubles when the room stamp group is complete.
Timeline crumbs bind Thin Ice ``stamp_group_id`` **16** (Disney ids 63–71).
Times.io keeps the shared arcade session spine (end-screen until ``z#lz``)
and Houdini-shaped ``zo`` stamp fields via :class:`GameEndStampInfo`.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from types import MappingProxyType

from timesio.domain.game_session import MiniGameDefinition, ScoreCreditMode
from timesio.domain.games.end_stamp import GameEndStampInfo
from timesio.domain.match import DEFAULT_MAX_SETTLE_COINS, DEFAULT_SCORE_COIN_DIVISOR
from timesio.enums import MatchFailureKind, SoloGameRulesKey, ThinIceStampKind
from timesio.errors import MatchError
from timesio.protocol.adapters.stamp import stamps_pipe_string

THIN_ICE_ROOM_EXT_ID = 909
THIN_ICE_STAMP_GROUP_ID = 16
# Classic CP wiki historically listed 18 mazes; post-stamp clients / Help Force
# scoring ceilings use 19 levels with max 2079 tiles + 33 coin bags.
THIN_ICE_LEVEL_COUNT = 19
THIN_ICE_NON_MEMBER_LEVEL_CAP = 10  # wiki: non-members play first 10 levels
THIN_ICE_MAX_COIN_BAGS = 33
THIN_ICE_MAX_TILES = 2079
THIN_ICE_COIN_BAG_POINTS = 100
THIN_ICE_ICE_BONUS_TILES = 480
THIN_ICE_ONE_BAG = 1
THIN_ICE_THREE_BAGS = 3
THIN_ICE_SIX_BAGS = 6
THIN_ICE_TEN_BAGS = 10
# Soft anti-cheat: perfect first-try run ~9.5k points (+ quick bonus).
THIN_ICE_MAX_CLIENT_SCORE = 50_000

# Timeline stamps.json group 16 (Disney Thin Ice).
THIN_ICE_STAMP_KIND_IDS: Mapping[ThinIceStampKind, int] = MappingProxyType(
    {
        ThinIceStampKind.ONE_COIN_BAG: 63,
        ThinIceStampKind.THREE_COIN_BAGS: 64,
        ThinIceStampKind.SIX_COIN_BAGS: 65,
        ThinIceStampKind.ICED_TREASURE: 66,
        ThinIceStampKind.TEN_COIN_BAGS: 67,
        ThinIceStampKind.ICE_BONUS: 68,
        ThinIceStampKind.ICE_TREKKER: 69,
        ThinIceStampKind.ALL_COIN_BAGS: 70,
        ThinIceStampKind.ICE_MASTER: 71,
    }
)

THIN_ICE_STAMP_IDS: tuple[int, ...] = tuple(sorted(THIN_ICE_STAMP_KIND_IDS.values()))


@dataclass(frozen=True, slots=True)
class ThinIceLevelResult:
    """One maze attempt for wiki point reconstruction (not inbound XT)."""

    tiles_melted: int
    solved: bool = False  # all ice on the level cleared
    first_try: bool = False
    coin_bags: int = 0


@dataclass(frozen=True, slots=True)
class ThinIceRunSummary:
    """Server-side reconstruction helpers for wiki scoring (not inbound XT)."""

    levels: tuple[ThinIceLevelResult, ...] = ()
    # When set, overrides sum(level.coin_bags) for stamps / bag points.
    coin_bags: int | None = None
    found_iced_treasure: bool = False
    blocks_pushed_correct: bool = False  # Ice Trekker
    quick_bonus_points: int = 0
    # Override: treat as the client ``zo`` score (points).
    settle_score: int | None = None


@dataclass(frozen=True, slots=True)
class ThinIceSettle:
    """Coins after ÷10 credit (+ optional all-stamps double) and stamp fields."""

    score: int
    coins: int
    doubled: bool
    stamp_info: GameEndStampInfo


@dataclass(frozen=True, slots=True)
class ThinIceRules:
    """Authoritative Thin Ice scoring + stamp end-screen surface."""

    rules_key: SoloGameRulesKey = SoloGameRulesKey.THIN_ICE
    room_ext_id: int = THIN_ICE_ROOM_EXT_ID
    stamp_group_id: int = THIN_ICE_STAMP_GROUP_ID
    level_count: int = THIN_ICE_LEVEL_COUNT
    non_member_level_cap: int = THIN_ICE_NON_MEMBER_LEVEL_CAP
    max_coin_bags: int = THIN_ICE_MAX_COIN_BAGS
    max_tiles: int = THIN_ICE_MAX_TILES
    coin_bag_points: int = THIN_ICE_COIN_BAG_POINTS
    ice_bonus_tiles: int = THIN_ICE_ICE_BONUS_TILES
    score_divisor: int = DEFAULT_SCORE_COIN_DIVISOR
    max_client_score: int = THIN_ICE_MAX_CLIENT_SCORE
    max_coins: int = DEFAULT_MAX_SETTLE_COINS
    stamp_ids: tuple[int, ...] = THIN_ICE_STAMP_IDS
    stamp_kind_ids: Mapping[ThinIceStampKind, int] | None = THIN_ICE_STAMP_KIND_IDS

    def points_for_level(self, level: ThinIceLevelResult) -> int:
        """Help Force / wiki: 1 pt/tile; ×2 if solved; ×3 if solved first try."""
        if level.tiles_melted < 0 or level.coin_bags < 0:
            raise MatchError(MatchFailureKind.SCORE_REJECTED)
        if level.first_try and not level.solved:
            raise MatchError(MatchFailureKind.SCORE_REJECTED)
        if level.solved and level.first_try:
            tile_points = level.tiles_melted * 3
        elif level.solved:
            tile_points = level.tiles_melted * 2
        else:
            tile_points = level.tiles_melted
        return tile_points + int(level.coin_bags) * self.coin_bag_points

    def tiles_melted(self, run: ThinIceRunSummary) -> int:
        return sum(int(level.tiles_melted) for level in run.levels)

    def levels_solved(self, run: ThinIceRunSummary) -> int:
        return sum(1 for level in run.levels if level.solved)

    def coin_bags_collected(self, run: ThinIceRunSummary) -> int:
        if run.coin_bags is not None:
            return int(run.coin_bags)
        return sum(int(level.coin_bags) for level in run.levels)

    def points_for_run(self, run: ThinIceRunSummary) -> int:
        if run.quick_bonus_points < 0:
            raise MatchError(MatchFailureKind.SCORE_REJECTED)
        total = sum(self.points_for_level(level) for level in run.levels)
        if run.coin_bags is not None:
            # Replace per-level bag points with the override total.
            level_bags = sum(int(level.coin_bags) for level in run.levels)
            total -= level_bags * self.coin_bag_points
            if run.coin_bags < 0:
                raise MatchError(MatchFailureKind.SCORE_REJECTED)
            total += int(run.coin_bags) * self.coin_bag_points
        return total + int(run.quick_bonus_points)

    def client_score_for_run(self, run: ThinIceRunSummary) -> int:
        """Client-reported ``zo`` score (points; Timeline ÷10 → coins)."""
        if run.settle_score is not None:
            if run.settle_score < 0:
                raise MatchError(MatchFailureKind.SCORE_REJECTED)
            return int(run.settle_score)
        tiles = self.tiles_melted(run)
        bags = self.coin_bags_collected(run)
        if tiles > self.max_tiles or bags > self.max_coin_bags:
            raise MatchError(MatchFailureKind.SCORE_REJECTED)
        if len(run.levels) > self.level_count:
            raise MatchError(MatchFailureKind.SCORE_REJECTED)
        return self.points_for_run(run)

    def stamp_kinds_for_run(
        self,
        run: ThinIceRunSummary,
    ) -> frozenset[ThinIceStampKind]:
        """Wiki stamp kinds implied by a reconstructed run (not inbound XT)."""
        kinds: set[ThinIceStampKind] = set()
        bags = self.coin_bags_collected(run)
        tiles = self.tiles_melted(run)
        solved = self.levels_solved(run)

        if bags >= THIN_ICE_ONE_BAG:
            kinds.add(ThinIceStampKind.ONE_COIN_BAG)
        if bags >= THIN_ICE_THREE_BAGS:
            kinds.add(ThinIceStampKind.THREE_COIN_BAGS)
        if bags >= THIN_ICE_SIX_BAGS:
            kinds.add(ThinIceStampKind.SIX_COIN_BAGS)
        if bags >= THIN_ICE_TEN_BAGS:
            kinds.add(ThinIceStampKind.TEN_COIN_BAGS)
        if bags >= self.max_coin_bags:
            kinds.add(ThinIceStampKind.ALL_COIN_BAGS)
        if tiles >= self.ice_bonus_tiles:
            kinds.add(ThinIceStampKind.ICE_BONUS)
        if run.found_iced_treasure:
            kinds.add(ThinIceStampKind.ICED_TREASURE)
        if run.blocks_pushed_correct:
            kinds.add(ThinIceStampKind.ICE_TREKKER)
        if solved >= self.level_count:
            kinds.add(ThinIceStampKind.ICE_MASTER)
        return frozenset(kinds)

    def stamp_ids_for_kinds(
        self,
        kinds: Sequence[ThinIceStampKind] | frozenset[ThinIceStampKind],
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
    ) -> ThinIceSettle:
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
        return ThinIceSettle(
            score=score,
            coins=coins,
            doubled=doubled,
            stamp_info=stamp_info,
        )


THIN_ICE_RULES = ThinIceRules()

THIN_ICE = MiniGameDefinition(
    key="thinice",
    name="Thin Ice",
    room_ext_id=THIN_ICE_ROOM_EXT_ID,
    score_mode=ScoreCreditMode.DIVIDE_BY_TEN,
    rules_key=SoloGameRulesKey.THIN_ICE.value,
    stamp_ids=THIN_ICE_STAMP_IDS,
)

__all__ = [
    "THIN_ICE",
    "THIN_ICE_COIN_BAG_POINTS",
    "THIN_ICE_ICE_BONUS_TILES",
    "THIN_ICE_LEVEL_COUNT",
    "THIN_ICE_MAX_CLIENT_SCORE",
    "THIN_ICE_MAX_COIN_BAGS",
    "THIN_ICE_MAX_TILES",
    "THIN_ICE_NON_MEMBER_LEVEL_CAP",
    "THIN_ICE_ROOM_EXT_ID",
    "THIN_ICE_RULES",
    "THIN_ICE_STAMP_GROUP_ID",
    "THIN_ICE_STAMP_IDS",
    "THIN_ICE_STAMP_KIND_IDS",
    "GameEndStampInfo",
    "ThinIceLevelResult",
    "ThinIceRules",
    "ThinIceRunSummary",
    "ThinIceSettle",
]
