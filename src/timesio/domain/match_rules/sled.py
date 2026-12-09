"""Sled Racing :class:`~timesio.domain.match.MatchRules` stub.

Clean-room thin rules for 2–4 seat Ski Hill tracks. Behavior oracle: MIT Houdini
``SledRacingLogic`` (arena ``999``, finish-order payouts ``[20, 10, 5, 5]`` coins)
+ public CP Protocol wiki — no GPL Timeline source.

Move tokens:
- ``pos|<x>|<y>|<time>`` — position update (does not finish)
- ``finish`` — claim the next place; payout scores sized for
  :class:`~timesio.domain.match.MatchSettler` (÷10)

Full client-auth race physics / stamp awards stay deferred.
"""

from __future__ import annotations

from collections.abc import Mapping, MutableMapping
from dataclasses import dataclass

from timesio.domain.match import MatchInputResult
from timesio.enums import MatchFailureKind, MatchRulesKey, SledMoveKind, SledOutcome

# Houdini coin payouts × MatchSettler divisor (score ÷ 10 → coins).
SLED_PAYOUT_SCORES: tuple[int, ...] = (200, 100, 50, 50)
SLED_MIN_SEATS = 2
SLED_MAX_SEATS = 4
SLED_ARENA_EXT_ID = 999
SKI_HILL_EXT_ID = 230
# Classic Ski Hill track ids + seat counts (Timeline/Houdini shape).
SLED_TRACK_DEFS: tuple[tuple[int, int], ...] = (
    (100, 4),
    (101, 3),
    (102, 2),
    (103, 2),
)


def _parse_xyz_time(parts: list[str]) -> tuple[float, float, float] | None:
    if len(parts) != 3:
        return None
    try:
        return float(parts[0]), float(parts[1]), float(parts[2])
    except ValueError:
        return None


def parse_sled_move(
    move: str,
) -> tuple[SledMoveKind, tuple[float, float, float] | None] | None:
    """Parse a Sled Racing move token.

    Accepted forms (Timeline ``zm`` seat,x,y,time + stub ``pos|…``):
    - ``finish``
    - ``pos|<x>|<y>|<time>`` (also ``,`` / space separators)
    - ``<x>|<y>|<time>``
    - ``<seat>|<x>|<y>|<time>`` (seat ignored; authority uses session seat)
    """
    text = move.strip().lower()
    if not text:
        return None
    if text == SledMoveKind.FINISH.value:
        return SledMoveKind.FINISH, None

    normalized = text.replace(",", "|").replace(" ", "|")
    parts = [p for p in normalized.split("|") if p]
    if not parts:
        return None

    if parts[0] == SledMoveKind.POS.value:
        pos = _parse_xyz_time(parts[1:])
        if pos is None:
            return None
        return SledMoveKind.POS, pos

    if len(parts) == 3:
        pos = _parse_xyz_time(parts)
        if pos is None:
            return None
        return SledMoveKind.POS, pos

    if len(parts) == 4:
        # Timeline client includes seat as the first ``zm`` arg.
        pos = _parse_xyz_time(parts[1:])
        if pos is None:
            return None
        return SledMoveKind.POS, pos

    return None


def _payout_scores(seat_count: int) -> tuple[int, ...]:
    if seat_count < SLED_MIN_SEATS or seat_count > SLED_MAX_SEATS:
        raise ValueError(f"Sled Racing supports {SLED_MIN_SEATS}–{SLED_MAX_SEATS} seats")
    return SLED_PAYOUT_SCORES[:seat_count]


def _finished_order(state: Mapping[str, object]) -> list[int]:
    raw = state["finished_order"]
    if not isinstance(raw, list):
        raise TypeError("sled finished_order must be a list")
    return [int(seat) for seat in raw]


def _scores_map(state: Mapping[str, object]) -> dict[int, int]:
    raw = state["scores"]
    if not isinstance(raw, dict):
        raise TypeError("sled scores must be a dict")
    return {int(k): int(v) for k, v in raw.items()}


def _positions(state: Mapping[str, object]) -> dict[int, tuple[float, float, float]]:
    raw = state["positions"]
    if not isinstance(raw, dict):
        raise TypeError("sled positions must be a dict")
    out: dict[int, tuple[float, float, float]] = {}
    for key, value in raw.items():
        if not isinstance(value, (tuple, list)) or len(value) != 3:
            raise TypeError("sled position must be a 3-tuple")
        out[int(key)] = (float(value[0]), float(value[1]), float(value[2]))
    return out


@dataclass
class SledMatchRules:
    """Thin Sled Racing rules: position updates + finish-order payouts."""

    rules_key: MatchRulesKey = MatchRulesKey.SLED
    payout_scores: tuple[int, ...] = SLED_PAYOUT_SCORES

    def initial_state(self, seat_count: int) -> MutableMapping[str, object]:
        payouts = _payout_scores(seat_count)
        return {
            "seat_count": seat_count,
            "payouts": list(payouts),
            "finished_order": [],
            "scores": {i: 0 for i in range(seat_count)},
            "positions": {},
            "finished": False,
            "outcome": SledOutcome.ONGOING.value,
        }

    def apply_input(
        self,
        state: MutableMapping[str, object],
        *,
        seat_index: int,
        penguin_id: int,
        move: str,
    ) -> MatchInputResult:
        del penguin_id
        if bool(state.get("finished")):
            return MatchInputResult(
                accepted=False,
                reason=MatchFailureKind.WRONG_PHASE,
            )
        seat_count_raw = state["seat_count"]
        if not isinstance(seat_count_raw, int):
            raise TypeError("sled seat_count must be an int")
        if seat_index < 0 or seat_index >= seat_count_raw:
            return MatchInputResult(
                accepted=False,
                reason=MatchFailureKind.INVALID_MOVE,
            )

        parsed = parse_sled_move(move)
        if parsed is None:
            return MatchInputResult(
                accepted=False,
                reason=MatchFailureKind.INVALID_MOVE,
            )
        kind, pos = parsed
        scores = _scores_map(state)

        if kind is SledMoveKind.POS:
            assert pos is not None
            positions = _positions(state)
            positions[seat_index] = pos
            state["positions"] = positions
            x, y, time_value = pos
            return MatchInputResult(
                accepted=True,
                finished=False,
                state_payload=self.wire_state(state),
                # Timeline / Houdini broadcast: seat, x, y, time (separate XT args).
                move_args=(seat_index, x, y, time_value),
                scores=scores,
            )

        order = _finished_order(state)
        if seat_index in order:
            return MatchInputResult(
                accepted=False,
                reason=MatchFailureKind.INVALID_MOVE,
            )
        payouts_raw = state["payouts"]
        if not isinstance(payouts_raw, list) or not payouts_raw:
            raise TypeError("sled payouts must be a non-empty list")
        place_score = int(payouts_raw[len(order)])
        order.append(seat_index)
        state["finished_order"] = order
        scores[seat_index] = place_score
        state["scores"] = scores

        if len(order) >= seat_count_raw:
            state["finished"] = True
            state["outcome"] = SledOutcome.FINISHED.value
            return MatchInputResult(
                accepted=True,
                finished=True,
                state_payload=self.wire_state(state),
                move_args=(seat_index, SledMoveKind.FINISH.value, place_score),
                scores=scores,
            )

        return MatchInputResult(
            accepted=True,
            finished=False,
            state_payload=self.wire_state(state),
            move_args=(seat_index, SledMoveKind.FINISH.value, place_score),
            scores=scores,
        )

    def forfeit(
        self,
        state: MutableMapping[str, object],
        *,
        seat_index: int,
        penguin_id: int,
    ) -> MatchInputResult:
        del penguin_id
        seat_count_raw = state["seat_count"]
        if not isinstance(seat_count_raw, int):
            raise TypeError("sled seat_count must be an int")
        scores = _scores_map(state)
        order = _finished_order(state)
        scores[seat_index] = 0
        if seat_index not in order:
            order.append(seat_index)
            state["finished_order"] = order
        for i in range(seat_count_raw):
            scores.setdefault(i, 0)
        state["scores"] = scores
        state["finished"] = True
        state["outcome"] = SledOutcome.FINISHED.value
        return MatchInputResult(
            accepted=True,
            finished=True,
            state_payload=self.wire_state(state),
            move_args=(seat_index, 0),
            scores=scores,
        )

    def wire_state(self, state: Mapping[str, object]) -> tuple[object, ...]:
        """``(finished_count, place0, place1, …)`` — finish order seats, else ``-1``."""
        seat_count_raw = state["seat_count"]
        if not isinstance(seat_count_raw, int):
            raise TypeError("sled seat_count must be an int")
        order = _finished_order(state)
        places: list[object] = [-1] * seat_count_raw
        for place, seat in enumerate(order):
            if 0 <= seat < seat_count_raw:
                places[seat] = place
        return (len(order), *places)


def sled_track_seat_count(waddle_id: int) -> int | None:
    """Return the classic seat count for a Ski Hill sled track id, if known."""
    for track_id, seats in SLED_TRACK_DEFS:
        if track_id == waddle_id:
            return seats
    return None


__all__ = [
    "SKI_HILL_EXT_ID",
    "SLED_ARENA_EXT_ID",
    "SLED_MAX_SEATS",
    "SLED_MIN_SEATS",
    "SLED_PAYOUT_SCORES",
    "SLED_TRACK_DEFS",
    "SledMatchRules",
    "parse_sled_move",
    "sled_track_seat_count",
]
