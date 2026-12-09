"""Mancala (Kalah) authoritative :class:`~timesio.domain.match.MatchRules`.

Clean-room 2×6 pits + stores. Behavior oracle: Club Penguin Protocol / How to
Play Mancala poster + MIT Houdini ``MancalaLogic`` (board layout indices, move
flags ``c``/``f``, coin settle magnitudes) — no GPL Timeline source.

Board (14 hollows): seat 0 owns pits ``0..5`` + store ``6``; seat 1 owns pits
``7..12`` + store ``13``. Move token is a pit index (``\"0\"`` … ``\"5\"`` or
``\"7\"`` … ``\"12\"``). Sowing is anticlockwise, skipping the opponent store.
Last stone in own store → free turn; last stone in empty own pit with stones
opposite → capture into own store. Game ends when either side's pits are empty;
totals are store + remaining pits. Settle scores sized for
:class:`~timesio.domain.match.MatchSettler` (÷10): win 100 → 10 coins,
draw/loss 50 → 5 coins (Houdini payout shape).
"""

from __future__ import annotations

from collections.abc import Mapping, MutableMapping, Sequence
from dataclasses import dataclass

from timesio.domain.match import MatchInputResult
from timesio.enums import MancalaMoveFlag, MancalaOutcome, MatchFailureKind, MatchRulesKey

MANCALA_BOARD_SIZE = 14
MANCALA_PITS_PER_SIDE = 6
MANCALA_INITIAL_STONES = 4
MANCALA_STORE_SEAT_ZERO = 6
MANCALA_STORE_SEAT_ONE = 13
MANCALA_WIN_SCORE = 100
MANCALA_LOSS_SCORE = 50
MANCALA_DRAW_SCORE = 50

_SEAT_ZERO_PITS: tuple[int, ...] = tuple(range(0, 6))
_SEAT_ONE_PITS: tuple[int, ...] = tuple(range(7, 13))


def parse_mancala_move(move: str) -> int | None:
    """Parse a move token into a pit index, or ``None`` if not an integer."""
    text = move.strip()
    if not text:
        return None
    try:
        return int(text)
    except ValueError:
        return None


def _pits_for_seat(seat_index: int) -> tuple[int, ...]:
    if seat_index == 0:
        return _SEAT_ZERO_PITS
    if seat_index == 1:
        return _SEAT_ONE_PITS
    raise ValueError(f"Mancala supports seats 0–1, got {seat_index}")


def _store_for_seat(seat_index: int) -> int:
    if seat_index == 0:
        return MANCALA_STORE_SEAT_ZERO
    if seat_index == 1:
        return MANCALA_STORE_SEAT_ONE
    raise ValueError(f"Mancala supports seats 0–1, got {seat_index}")


def _empty_board() -> list[int]:
    board = [MANCALA_INITIAL_STONES] * MANCALA_BOARD_SIZE
    board[MANCALA_STORE_SEAT_ZERO] = 0
    board[MANCALA_STORE_SEAT_ONE] = 0
    return board


def _board_from_state(state: Mapping[str, object]) -> list[int]:
    raw = state["board"]
    if not isinstance(raw, list) or len(raw) != MANCALA_BOARD_SIZE:
        raise TypeError("mancala board must be a 14-int list")
    return [int(cell) for cell in raw]


def _side_empty(board: Sequence[int], seat_index: int) -> bool:
    return sum(board[pit] for pit in _pits_for_seat(seat_index)) == 0


def _side_total(board: Sequence[int], seat_index: int) -> int:
    store = board[_store_for_seat(seat_index)]
    return store + sum(board[pit] for pit in _pits_for_seat(seat_index))


def _sweep_remaining(board: list[int]) -> None:
    """Move leftover pits into each seat's store for a settled wire board."""
    for seat in (0, 1):
        store = _store_for_seat(seat)
        for pit in _pits_for_seat(seat):
            board[store] += board[pit]
            board[pit] = 0


def _scores_for_outcome(
    *,
    outcome: MancalaOutcome,
    winner_seat: int | None,
    seat_count: int,
) -> dict[int, int]:
    if outcome is MancalaOutcome.DRAW:
        return {i: MANCALA_DRAW_SCORE for i in range(seat_count)}
    if outcome is MancalaOutcome.WIN and winner_seat is not None:
        return {
            i: (MANCALA_WIN_SCORE if i == winner_seat else MANCALA_LOSS_SCORE)
            for i in range(seat_count)
        }
    return {i: 0 for i in range(seat_count)}


def _wire_move_flag(flag: MancalaMoveFlag) -> str:
    """Houdini ``zm`` third arg: empty / ``c`` / ``f``."""
    if flag is MancalaMoveFlag.NONE:
        return ""
    return flag.value


def _sow(
    board: list[int],
    *,
    hollow: int,
    seat_index: int,
) -> tuple[int, MancalaMoveFlag]:
    """Distribute stones from ``hollow``; return ``(final_hollow, flag)``."""
    hand = board[hollow]
    board[hollow] = 0
    my_store = _store_for_seat(seat_index)
    opp_store = _store_for_seat(1 - seat_index)
    my_pits = set(_pits_for_seat(seat_index))
    cursor = hollow

    while hand > 0:
        cursor = (cursor + 1) % MANCALA_BOARD_SIZE
        if cursor == opp_store:
            continue
        # Capture: last stone into empty own pit with stones opposite.
        if hand == 1 and board[cursor] == 0 and cursor in my_pits:
            opposite = 12 - cursor
            if board[opposite] > 0:
                board[my_store] += board[opposite] + 1
                board[opposite] = 0
                return cursor, MancalaMoveFlag.CAPTURE
        board[cursor] += 1
        hand -= 1

    if cursor == my_store:
        return cursor, MancalaMoveFlag.FREE_TURN
    return cursor, MancalaMoveFlag.NONE


@dataclass
class MancalaMatchRules:
    """Authoritative Mancala rules for two-seat Book Room tables."""

    rules_key: MatchRulesKey = MatchRulesKey.MANCALA
    board_size: int = MANCALA_BOARD_SIZE
    pits_per_side: int = MANCALA_PITS_PER_SIDE
    initial_stones: int = MANCALA_INITIAL_STONES

    def initial_state(self, seat_count: int) -> MutableMapping[str, object]:
        if seat_count != 2:
            raise ValueError("Mancala requires exactly 2 seats")
        return {
            "board": _empty_board(),
            "turn": 0,
            "finished": False,
            "winner_seat": None,
            "outcome": MancalaOutcome.ONGOING.value,
            "last_move": None,
            "last_flag": MancalaMoveFlag.NONE.value,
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
        if seat_index not in (0, 1):
            return MatchInputResult(
                accepted=False,
                reason=MatchFailureKind.INVALID_MOVE,
            )
        turn = state["turn"]
        if not isinstance(turn, int) or turn != seat_index:
            return MatchInputResult(
                accepted=False,
                reason=MatchFailureKind.NOT_YOUR_TURN,
            )

        hollow = parse_mancala_move(move)
        if hollow is None:
            return MatchInputResult(
                accepted=False,
                reason=MatchFailureKind.INVALID_MOVE,
            )
        board = _board_from_state(state)
        my_pits = _pits_for_seat(seat_index)
        if hollow not in my_pits or board[hollow] <= 0:
            return MatchInputResult(
                accepted=False,
                reason=MatchFailureKind.INVALID_MOVE,
            )

        _final_hollow, flag = _sow(board, hollow=hollow, seat_index=seat_index)
        del _final_hollow
        wire_flag = _wire_move_flag(flag)
        state["board"] = board
        state["last_move"] = hollow
        state["last_flag"] = wire_flag

        if _side_empty(board, 0) or _side_empty(board, 1):
            total_zero = _side_total(board, 0)
            total_one = _side_total(board, 1)
            _sweep_remaining(board)
            state["board"] = board
            state["finished"] = True
            if total_zero == total_one:
                state["winner_seat"] = None
                state["outcome"] = MancalaOutcome.DRAW.value
                outcome = MancalaOutcome.DRAW
                winner: int | None = None
            else:
                winner = 0 if total_zero > total_one else 1
                state["winner_seat"] = winner
                state["outcome"] = MancalaOutcome.WIN.value
                outcome = MancalaOutcome.WIN
            scores = _scores_for_outcome(
                outcome=outcome,
                winner_seat=winner,
                seat_count=2,
            )
            return MatchInputResult(
                accepted=True,
                finished=True,
                state_payload=self.wire_state(state),
                move_args=(seat_index, hollow, wire_flag),
                scores=scores,
            )

        if flag is not MancalaMoveFlag.FREE_TURN:
            state["turn"] = 1 - seat_index

        return MatchInputResult(
            accepted=True,
            finished=False,
            state_payload=self.wire_state(state),
            move_args=(seat_index, hollow, wire_flag),
            scores={0: 0, 1: 0},
        )

    def forfeit(
        self,
        state: MutableMapping[str, object],
        *,
        seat_index: int,
        penguin_id: int,
    ) -> MatchInputResult:
        del penguin_id
        winner = 1 - seat_index if seat_index in (0, 1) else None
        state["finished"] = True
        state["winner_seat"] = winner
        state["outcome"] = MancalaOutcome.WIN.value
        scores = _scores_for_outcome(
            outcome=MancalaOutcome.WIN,
            winner_seat=winner,
            seat_count=2,
        )
        scores[seat_index] = 0
        return MatchInputResult(
            accepted=True,
            finished=True,
            state_payload=self.wire_state(state),
            move_args=(seat_index, 0),
            scores=scores,
        )

    def wire_state(self, state: Mapping[str, object]) -> tuple[object, ...]:
        """``(turn, winner_or_-1, board_csv)`` — 14 hollow counts."""
        board = _board_from_state(state)
        board_csv = ",".join(str(cell) for cell in board)
        turn = state["turn"]
        winner = state.get("winner_seat")
        turn_token: object = int(turn) if isinstance(turn, int) else -1
        winner_token: object = int(winner) if isinstance(winner, int) else -1
        return (turn_token, winner_token, board_csv)


__all__ = [
    "MANCALA_BOARD_SIZE",
    "MANCALA_DRAW_SCORE",
    "MANCALA_INITIAL_STONES",
    "MANCALA_LOSS_SCORE",
    "MANCALA_PITS_PER_SIDE",
    "MANCALA_STORE_SEAT_ONE",
    "MANCALA_STORE_SEAT_ZERO",
    "MANCALA_WIN_SCORE",
    "MancalaMatchRules",
    "parse_mancala_move",
]
