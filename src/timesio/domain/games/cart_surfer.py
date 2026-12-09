"""Cart Surfer (room 905) — solo score / rules / stamps surface.

Clean-room (Apache-2.0): Timeline solo ``zo`` settle + Club Penguin wiki
gameplay/scoring as primary (wiki verifies Timeline); MIT Houdini ``zo`` stamp
end-screen field shape secondary. No GPL Timeline source copied.

Timeline ``handleGameOver`` credits ``round(score / 10)`` for solo ``Game``
rooms (including 905) and doubles when the room stamp group is complete.
Timeline crumbs bind Cart Surfer ``stamp_group_id`` **28** (Disney ids
206–228). Times.io keeps the shared arcade session spine (end-screen until
``z#lz``) and Houdini-shaped ``zo`` stamp fields via :class:`GameEndStampInfo`.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from types import MappingProxyType

from timesio.domain.game_session import MiniGameDefinition, ScoreCreditMode
from timesio.domain.games.end_stamp import GameEndStampInfo
from timesio.domain.match import DEFAULT_MAX_SETTLE_COINS, DEFAULT_SCORE_COIN_DIVISOR
from timesio.enums import (
    CartSurferStampKind,
    CartSurferTrick,
    MatchFailureKind,
    SoloGameRulesKey,
)
from timesio.errors import MatchError
from timesio.protocol.adapters.stamp import stamps_pipe_string

CART_SURFER_ROOM_EXT_ID = 905
CART_SURFER_STAMP_GROUP_ID = 28
CART_SURFER_STARTING_LIVES = 3
CART_SURFER_MAX_LIVES = 3
CART_SURFER_TRICK_MASTER_COUNT = 14  # Jump excluded
CART_SURFER_IN_CART_TRICKS_FOR_MARVEL = 10
CART_SURFER_OUT_CART_TRICKS_FOR_MISSION = 10
CART_SURFER_CORNERS_FOR_GRIND = 8
CART_SURFER_CORNERS_FOR_SURF = 8
CART_SURFER_FLIP_MANIA_STREAK = 20
CART_SURFER_ULTIMATE_DUO_TRICKS = 20
CART_SURFER_CART_PRO_COINS = 150
CART_SURFER_CART_EXPERT_COINS = 250
CART_SURFER_CART_MASTER_COINS = 350
# Soft anti-cheat: wiki efficient runs ~4.5k points / ~450 coins.
CART_SURFER_MAX_CLIENT_SCORE = 100_000

# Wiki fixed trick points (first occurrence). Surf Turn / Cart Grind scale by hold.
_CART_SURFER_TRICK_POINTS: dict[CartSurferTrick, int] = {
    CartSurferTrick.JUMP: 0,
    CartSurferTrick.SURF_JUMP: 20,
    CartSurferTrick.TURN_LEFT: 10,
    CartSurferTrick.TURN_RIGHT: 10,
    CartSurferTrick.SURF_TURN_LEFT: 15,  # floor of wiki 15–60
    CartSurferTrick.SURF_TURN_RIGHT: 15,
    CartSurferTrick.CART_GRIND_LEFT: 20,  # floor of wiki 20–90
    CartSurferTrick.CART_GRIND_RIGHT: 20,
    CartSurferTrick.SPIN_LEFT: 80,
    CartSurferTrick.SPIN_RIGHT: 80,
    CartSurferTrick.LEAP: 50,
    CartSurferTrick.CART_SLAM: 30,
    CartSurferTrick.FLIP: 100,
    CartSurferTrick.HANDSTAND: 80,
    CartSurferTrick.RUN_ON_TRACKS: 80,
}
CART_SURFER_TRICK_POINTS: Mapping[CartSurferTrick, int] = MappingProxyType(
    _CART_SURFER_TRICK_POINTS
)

_GRIND_TRICKS = frozenset(
    {CartSurferTrick.CART_GRIND_LEFT, CartSurferTrick.CART_GRIND_RIGHT}
)

CART_SURFER_IN_CART_TRICKS: frozenset[CartSurferTrick] = frozenset(
    {
        CartSurferTrick.JUMP,
        CartSurferTrick.TURN_LEFT,
        CartSurferTrick.TURN_RIGHT,
        CartSurferTrick.CART_GRIND_LEFT,
        CartSurferTrick.CART_GRIND_RIGHT,
        CartSurferTrick.SPIN_LEFT,
        CartSurferTrick.SPIN_RIGHT,
        CartSurferTrick.LEAP,
        CartSurferTrick.CART_SLAM,
        CartSurferTrick.FLIP,
    }
)

CART_SURFER_OUT_CART_TRICKS: frozenset[CartSurferTrick] = frozenset(
    {
        CartSurferTrick.SURF_JUMP,
        CartSurferTrick.SURF_TURN_LEFT,
        CartSurferTrick.SURF_TURN_RIGHT,
        CartSurferTrick.HANDSTAND,
        CartSurferTrick.RUN_ON_TRACKS,
    }
)

CART_SURFER_TRICK_MASTER_TRICKS: frozenset[CartSurferTrick] = frozenset(
    trick for trick in CartSurferTrick if trick is not CartSurferTrick.JUMP
)

# Timeline stamps.json group 28 (Disney Cart Surfer).
CART_SURFER_STAMP_KIND_IDS: Mapping[CartSurferStampKind, int] = MappingProxyType(
    {
        CartSurferStampKind.CART_PRO: 206,
        CartSurferStampKind.CART_EXPERT: 208,
        CartSurferStampKind.CART_MASTER: 210,
        CartSurferStampKind.GREAT_BALANCE: 212,
        CartSurferStampKind.MINE_MARVEL: 214,
        CartSurferStampKind.MINE_MISSION: 216,
        CartSurferStampKind.TRICK_MASTER: 218,
        CartSurferStampKind.MINE_GRIND: 220,
        CartSurferStampKind.SURFS_UP: 222,
        CartSurferStampKind.FLIP_MANIA: 224,
        CartSurferStampKind.ULTIMATE_DUO: 226,
        CartSurferStampKind.PUFFLE_POWER: 228,
    }
)

CART_SURFER_STAMP_IDS: tuple[int, ...] = tuple(
    sorted(CART_SURFER_STAMP_KIND_IDS.values())
)


@dataclass(frozen=True, slots=True)
class CartSurferTrickEvent:
    """One trick performance for wiki point reconstruction (not inbound XT)."""

    trick: CartSurferTrick
    hold_bonus: int = 0  # Surf Turn / Cart Grind duration bonus above floor
    crashed: bool = False


@dataclass(frozen=True, slots=True)
class CartSurferRunSummary:
    """Server-side reconstruction helpers for wiki scoring (not inbound XT)."""

    tricks: tuple[CartSurferTrickEvent, ...] = ()
    lives_remaining: int = CART_SURFER_STARTING_LIVES
    recovered_wobble: bool = False
    recovered_wobble_with_puffle: bool = False
    grind_corners: int = 0
    surf_corners: int = 0
    flip_streak: int = 0
    tricks_with_puffle: int = 0
    # Override coin-scale path: treat as the client ``zo`` score (points).
    settle_score: int | None = None


@dataclass(frozen=True, slots=True)
class CartSurferSettle:
    """Coins after ÷10 credit (+ optional all-stamps double) and stamp fields."""

    score: int
    coins: int
    doubled: bool
    stamp_info: GameEndStampInfo


@dataclass(frozen=True, slots=True)
class CartSurferRules:
    """Authoritative Cart Surfer scoring + stamp end-screen surface."""

    rules_key: SoloGameRulesKey = SoloGameRulesKey.CART_SURFER
    room_ext_id: int = CART_SURFER_ROOM_EXT_ID
    stamp_group_id: int = CART_SURFER_STAMP_GROUP_ID
    starting_lives: int = CART_SURFER_STARTING_LIVES
    max_lives: int = CART_SURFER_MAX_LIVES
    score_divisor: int = DEFAULT_SCORE_COIN_DIVISOR
    max_client_score: int = CART_SURFER_MAX_CLIENT_SCORE
    max_coins: int = DEFAULT_MAX_SETTLE_COINS
    stamp_ids: tuple[int, ...] = CART_SURFER_STAMP_IDS
    stamp_kind_ids: Mapping[CartSurferStampKind, int] | None = CART_SURFER_STAMP_KIND_IDS

    def base_points_for_trick(self, trick: CartSurferTrick) -> int:
        return int(CART_SURFER_TRICK_POINTS[trick])

    def points_for_events(self, events: Sequence[CartSurferTrickEvent]) -> int:
        """Sum wiki trick points with repeat-halving (Cart Grind exempt)."""
        total = 0
        previous: CartSurferTrick | None = None
        for event in events:
            if event.crashed:
                previous = None
                continue
            if event.hold_bonus < 0:
                raise MatchError(MatchFailureKind.SCORE_REJECTED)
            base = self.base_points_for_trick(event.trick) + int(event.hold_bonus)
            if previous is event.trick and event.trick not in _GRIND_TRICKS:
                base //= 2
            total += base
            previous = event.trick
        return total

    def client_score_for_run(self, run: CartSurferRunSummary) -> int:
        """Client-reported ``zo`` score (trick points; Timeline ÷10 → coins)."""
        if run.settle_score is not None:
            if run.settle_score < 0:
                raise MatchError(MatchFailureKind.SCORE_REJECTED)
            return int(run.settle_score)
        return self.points_for_events(run.tricks)

    def distinct_trick_master_tricks(
        self,
        events: Sequence[CartSurferTrickEvent],
    ) -> frozenset[CartSurferTrick]:
        return frozenset(
            event.trick
            for event in events
            if not event.crashed and event.trick in CART_SURFER_TRICK_MASTER_TRICKS
        )

    def count_tricks(
        self,
        events: Sequence[CartSurferTrickEvent],
        *,
        membership: frozenset[CartSurferTrick],
    ) -> int:
        return sum(
            1 for event in events if not event.crashed and event.trick in membership
        )

    def stamp_kinds_for_run(
        self,
        run: CartSurferRunSummary,
    ) -> frozenset[CartSurferStampKind]:
        """Wiki stamp kinds implied by a reconstructed run (not inbound XT)."""
        kinds: set[CartSurferStampKind] = set()
        coins = self.coins_for_score(self.client_score_for_run(run))
        in_cart = self.count_tricks(run.tricks, membership=CART_SURFER_IN_CART_TRICKS)
        out_cart = self.count_tricks(run.tricks, membership=CART_SURFER_OUT_CART_TRICKS)
        distinct = self.distinct_trick_master_tricks(run.tricks)

        if run.recovered_wobble:
            kinds.add(CartSurferStampKind.GREAT_BALANCE)
        if coins >= CART_SURFER_CART_PRO_COINS:
            kinds.add(CartSurferStampKind.CART_PRO)
        if in_cart >= CART_SURFER_IN_CART_TRICKS_FOR_MARVEL:
            kinds.add(CartSurferStampKind.MINE_MARVEL)
        if out_cart >= CART_SURFER_OUT_CART_TRICKS_FOR_MISSION:
            kinds.add(CartSurferStampKind.MINE_MISSION)
        if len(distinct) >= CART_SURFER_TRICK_MASTER_COUNT:
            kinds.add(CartSurferStampKind.TRICK_MASTER)
        if run.recovered_wobble_with_puffle:
            kinds.add(CartSurferStampKind.PUFFLE_POWER)
        if coins >= CART_SURFER_CART_EXPERT_COINS:
            kinds.add(CartSurferStampKind.CART_EXPERT)
        if run.grind_corners >= CART_SURFER_CORNERS_FOR_GRIND:
            kinds.add(CartSurferStampKind.MINE_GRIND)
        if run.surf_corners >= CART_SURFER_CORNERS_FOR_SURF:
            kinds.add(CartSurferStampKind.SURFS_UP)
        if run.flip_streak >= CART_SURFER_FLIP_MANIA_STREAK:
            kinds.add(CartSurferStampKind.FLIP_MANIA)
        if run.tricks_with_puffle >= CART_SURFER_ULTIMATE_DUO_TRICKS:
            kinds.add(CartSurferStampKind.ULTIMATE_DUO)
        if coins >= CART_SURFER_CART_MASTER_COINS:
            kinds.add(CartSurferStampKind.CART_MASTER)
        return frozenset(kinds)

    def stamp_ids_for_kinds(
        self,
        kinds: Sequence[CartSurferStampKind] | frozenset[CartSurferStampKind],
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
    ) -> CartSurferSettle:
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
        return CartSurferSettle(
            score=score,
            coins=coins,
            doubled=doubled,
            stamp_info=stamp_info,
        )


CART_SURFER_RULES = CartSurferRules()

CART_SURFER = MiniGameDefinition(
    key="cart",
    name="Cart Surfer",
    room_ext_id=CART_SURFER_ROOM_EXT_ID,
    score_mode=ScoreCreditMode.DIVIDE_BY_TEN,
    rules_key=SoloGameRulesKey.CART_SURFER.value,
    stamp_ids=CART_SURFER_STAMP_IDS,
)

__all__ = [
    "CART_SURFER",
    "CART_SURFER_CART_EXPERT_COINS",
    "CART_SURFER_CART_MASTER_COINS",
    "CART_SURFER_CART_PRO_COINS",
    "CART_SURFER_CORNERS_FOR_GRIND",
    "CART_SURFER_CORNERS_FOR_SURF",
    "CART_SURFER_FLIP_MANIA_STREAK",
    "CART_SURFER_IN_CART_TRICKS",
    "CART_SURFER_IN_CART_TRICKS_FOR_MARVEL",
    "CART_SURFER_MAX_CLIENT_SCORE",
    "CART_SURFER_MAX_LIVES",
    "CART_SURFER_OUT_CART_TRICKS",
    "CART_SURFER_OUT_CART_TRICKS_FOR_MISSION",
    "CART_SURFER_ROOM_EXT_ID",
    "CART_SURFER_RULES",
    "CART_SURFER_STAMP_GROUP_ID",
    "CART_SURFER_STAMP_IDS",
    "CART_SURFER_STAMP_KIND_IDS",
    "CART_SURFER_STARTING_LIVES",
    "CART_SURFER_TRICK_MASTER_COUNT",
    "CART_SURFER_TRICK_MASTER_TRICKS",
    "CART_SURFER_TRICK_POINTS",
    "CART_SURFER_ULTIMATE_DUO_TRICKS",
    "CartSurferRules",
    "CartSurferRunSummary",
    "CartSurferSettle",
    "CartSurferTrickEvent",
    "GameEndStampInfo",
]
