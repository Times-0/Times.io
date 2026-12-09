"""Puffle Round-Up (room 902) — solo score / rules / stamps surface.

Clean-room (Apache-2.0): Club Penguin wiki gameplay + scoring primary; MIT
Houdini ``default_score_games`` / ``zo`` stamp end-screen secondary. No GPL
Timeline source.

Classic Disney Club Penguin listed Puffle Round-Up as **no stamps**
(``stamp_group_id`` 0). Remake stamp *kinds* are documented for catalog
binding; the default title ships with an empty ``stamp_ids`` group and still
emits Houdini-shaped ``zo`` stamp fields (empty recent / zero group totals).

Wiki score → coins: ``(puffles_caught × seconds_remaining) / 10``. The client
reports ``caught × remaining`` as the settle score; room 902 is not in Houdini
``default_score_games``, so Times.io credits ``round(score / 10)``.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from types import MappingProxyType

from timesio.domain.game_session import MiniGameDefinition, ScoreCreditMode
from timesio.domain.games.end_stamp import GameEndStampInfo
from timesio.domain.match import DEFAULT_MAX_SETTLE_COINS, DEFAULT_SCORE_COIN_DIVISOR
from timesio.enums import (
    MatchFailureKind,
    PuffleRoundupColor,
    PuffleRoundupStampKind,
    SoloGameRulesKey,
)
from timesio.errors import MatchError
from timesio.protocol.adapters.stamp import stamps_pipe_string

PUFFLE_ROUNDUP_ROOM_EXT_ID = 902
PUFFLE_ROUNDUP_ROUND_TICKS = 120  # wiki: 120 half-seconds after 2007 double-coin
PUFFLE_ROUNDUP_CLASSIC_FIELD_SIZE = 10  # full roundup = all classic colors
PUFFLE_ROUNDUP_WANDER_AFTER_LEVEL = 3  # remake: puffles wander from level 4
PUFFLE_ROUNDUP_NICK_OF_TIME_MAX_REMAINING = 4  # < 5 seconds left
PUFFLE_ROUNDUP_ULTIMATE_HERDER_COINS = 145
PUFFLE_ROUNDUP_PRO_HERDER_COINS = 500
PUFFLE_ROUNDUP_COIN_COLLECTOR_COINS = 2500
PUFFLE_ROUNDUP_MONOCHROME_COINS = 120
PUFFLE_ROUNDUP_GOLD_RUSH_COUNT = 3
PUFFLE_ROUNDUP_FAIL_STREAK_FOR_WILD = 3
# Soft anti-cheat: 10 caught × 120 remaining = 1200 client score typical max;
# remake fields with more puffles can run higher.
PUFFLE_ROUNDUP_MAX_CLIENT_SCORE = 50_000

# Wiki speed / sensitivity (classic herd). Higher sensitivity = larger cursor radius.
PUFFLE_ROUNDUP_STATS: Mapping[PuffleRoundupColor, tuple[int, int]] = MappingProxyType(
    {
        PuffleRoundupColor.BLUE: (7, 45),
        PuffleRoundupColor.PINK: (11, 55),
        PuffleRoundupColor.GREEN: (12, 90),
        PuffleRoundupColor.BLACK: (9, 100),
        PuffleRoundupColor.PURPLE: (10, 100),
        PuffleRoundupColor.RED: (10, 120),
        PuffleRoundupColor.YELLOW: (7, 70),
        PuffleRoundupColor.WHITE: (5, 40),
        PuffleRoundupColor.ORANGE: (12, 110),
        PuffleRoundupColor.BROWN: (12, 110),
    }
)


@dataclass(frozen=True, slots=True)
class PuffleRoundupRunSummary:
    """Server-side reconstruction helpers for wiki scoring (not inbound XT)."""

    puffles_caught: int = 0
    puffles_escaped: int = 0
    seconds_remaining: int = 0
    field_size: int = PUFFLE_ROUNDUP_CLASSIC_FIELD_SIZE
    level: int = 1
    fail_streak: int = 0
    session_coins: int = 0
    playthrough_coins: int = 0
    monochrome_coins: int = 0
    gold_puffles_caught: int = 0
    failed: bool = False


@dataclass(frozen=True, slots=True)
class PuffleRoundupSettle:
    """Coins after score credit (+ optional all-stamps double) and stamp fields."""

    score: int
    coins: int
    doubled: bool
    stamp_info: GameEndStampInfo


@dataclass(frozen=True, slots=True)
class PuffleRoundUpRules:
    """Authoritative Puffle Round-Up scoring + stamp end-screen surface."""

    rules_key: SoloGameRulesKey = SoloGameRulesKey.PUFFLE_ROUNDUP
    room_ext_id: int = PUFFLE_ROUNDUP_ROOM_EXT_ID
    round_ticks: int = PUFFLE_ROUNDUP_ROUND_TICKS
    classic_field_size: int = PUFFLE_ROUNDUP_CLASSIC_FIELD_SIZE
    wander_after_level: int = PUFFLE_ROUNDUP_WANDER_AFTER_LEVEL
    nick_of_time_max_remaining: int = PUFFLE_ROUNDUP_NICK_OF_TIME_MAX_REMAINING
    ultimate_herder_coins: int = PUFFLE_ROUNDUP_ULTIMATE_HERDER_COINS
    pro_herder_coins: int = PUFFLE_ROUNDUP_PRO_HERDER_COINS
    coin_collector_coins: int = PUFFLE_ROUNDUP_COIN_COLLECTOR_COINS
    monochrome_coins: int = PUFFLE_ROUNDUP_MONOCHROME_COINS
    gold_rush_count: int = PUFFLE_ROUNDUP_GOLD_RUSH_COUNT
    fail_streak_for_wild: int = PUFFLE_ROUNDUP_FAIL_STREAK_FOR_WILD
    score_divisor: int = DEFAULT_SCORE_COIN_DIVISOR
    max_client_score: int = PUFFLE_ROUNDUP_MAX_CLIENT_SCORE
    max_coins: int = DEFAULT_MAX_SETTLE_COINS
    # Classic Disney CP: empty. Remake catalogs may bind positive ids.
    stamp_ids: tuple[int, ...] = ()
    stamp_kind_ids: Mapping[PuffleRoundupStampKind, int] | None = None
    color_stats: Mapping[PuffleRoundupColor, tuple[int, int]] = field(
        default_factory=lambda: PUFFLE_ROUNDUP_STATS
    )

    def speed_for(self, color: PuffleRoundupColor) -> int:
        return self.color_stats[color][0]

    def sensitivity_for(self, color: PuffleRoundupColor) -> int:
        return self.color_stats[color][1]

    def puffles_wander(self, level: int) -> bool:
        """Remake wiki: after level 3, puffles may move / flee on their own."""
        if level < 1:
            raise ValueError("Puffle Round-Up level must be >= 1")
        return level > self.wander_after_level

    def is_full_roundup(self, run: PuffleRoundupRunSummary) -> bool:
        field = run.field_size if run.field_size > 0 else self.classic_field_size
        return (
            run.puffles_caught >= field
            and run.puffles_escaped == 0
            and not run.failed
        )

    def client_score_for_run(self, run: PuffleRoundupRunSummary) -> int:
        """Compose client-reported score: ``caught × seconds_remaining``.

        Wiki coins are ``score / 10``; Times.io settle uses
        :meth:`coins_for_score` (``round``).
        """
        if (
            run.puffles_caught < 0
            or run.puffles_escaped < 0
            or run.seconds_remaining < 0
            or run.seconds_remaining > self.round_ticks
        ):
            raise MatchError(MatchFailureKind.SCORE_REJECTED)
        return int(run.puffles_caught) * int(run.seconds_remaining)

    def stamp_kinds_for_run(
        self, run: PuffleRoundupRunSummary
    ) -> frozenset[PuffleRoundupStampKind]:
        """Wiki remake stamp kinds implied by a reconstructed run (not inbound XT)."""
        kinds: set[PuffleRoundupStampKind] = set()
        if run.fail_streak >= self.fail_streak_for_wild:
            kinds.add(PuffleRoundupStampKind.BACK_TO_THE_WILD)
        full = self.is_full_roundup(run)
        if full:
            kinds.add(PuffleRoundupStampKind.FULL_ROUNDUP)
            if run.seconds_remaining <= self.nick_of_time_max_remaining:
                kinds.add(PuffleRoundupStampKind.NICK_OF_TIME)
        round_coins = self.coins_for_score(self.client_score_for_run(run))
        if round_coins >= self.ultimate_herder_coins:
            kinds.add(PuffleRoundupStampKind.ULTIMATE_HERDER)
        if run.session_coins >= self.coin_collector_coins:
            kinds.add(PuffleRoundupStampKind.COIN_COLLECTOR)
        if run.playthrough_coins >= self.pro_herder_coins:
            kinds.add(PuffleRoundupStampKind.PRO_HERDER)
        if run.monochrome_coins >= self.monochrome_coins:
            kinds.add(PuffleRoundupStampKind.MONOCHROME)
        if run.gold_puffles_caught >= self.gold_rush_count:
            kinds.add(PuffleRoundupStampKind.GOLD_RUSH)
        return frozenset(kinds)

    def stamp_ids_for_kinds(
        self,
        kinds: Sequence[PuffleRoundupStampKind] | frozenset[PuffleRoundupStampKind],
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
    ) -> PuffleRoundupSettle:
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
        return PuffleRoundupSettle(
            score=score,
            coins=coins,
            doubled=doubled,
            stamp_info=stamp_info,
        )


PUFFLE_ROUNDUP_RULES = PuffleRoundUpRules()

PUFFLE_ROUNDUP = MiniGameDefinition(
    key="roundup",
    name="Puffle Round-Up",
    room_ext_id=PUFFLE_ROUNDUP_ROOM_EXT_ID,
    score_mode=ScoreCreditMode.DIVIDE_BY_TEN,
    rules_key=SoloGameRulesKey.PUFFLE_ROUNDUP.value,
    stamp_ids=(),
)

__all__ = [
    "PUFFLE_ROUNDUP",
    "PUFFLE_ROUNDUP_CLASSIC_FIELD_SIZE",
    "PUFFLE_ROUNDUP_COIN_COLLECTOR_COINS",
    "PUFFLE_ROUNDUP_FAIL_STREAK_FOR_WILD",
    "PUFFLE_ROUNDUP_GOLD_RUSH_COUNT",
    "PUFFLE_ROUNDUP_MAX_CLIENT_SCORE",
    "PUFFLE_ROUNDUP_MONOCHROME_COINS",
    "PUFFLE_ROUNDUP_NICK_OF_TIME_MAX_REMAINING",
    "PUFFLE_ROUNDUP_PRO_HERDER_COINS",
    "PUFFLE_ROUNDUP_ROOM_EXT_ID",
    "PUFFLE_ROUNDUP_ROUND_TICKS",
    "PUFFLE_ROUNDUP_RULES",
    "PUFFLE_ROUNDUP_STATS",
    "PUFFLE_ROUNDUP_ULTIMATE_HERDER_COINS",
    "PUFFLE_ROUNDUP_WANDER_AFTER_LEVEL",
    "PuffleRoundUpRules",
    "PuffleRoundupRunSummary",
    "PuffleRoundupSettle",
]
