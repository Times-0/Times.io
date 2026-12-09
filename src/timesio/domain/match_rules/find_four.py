"""Find Four (Connect Four) authoritative :class:`~timesio.domain.match.MatchRules`.

Clean-room 7×6 / four-in-a-row rules. Behavior oracle: Club Penguin Protocol
wiki table games + MIT Houdini ``ConnectFourLogic`` (board layout, gravity,
coin settle magnitudes) — no GPL Timeline source.

Move token: ``\"col,row\"`` (0-based; row 0 = top) or bare ``\"col\"`` (gravity
drops to the lowest empty cell). Settle scores are sized for
:class:`~timesio.domain.match.MatchSettler` (÷10): win 100 → 10 coins, draw/loss
50 → 5 coins (Houdini payout shape).
"""

from __future__ import annotations

from collections.abc import Mapping, MutableMapping, Sequence
from dataclasses import dataclass

from timesio.domain.match import MatchInputResult
from timesio.enums import FindFourCell, FindFourOutcome, MatchFailureKind, MatchRulesKey

FIND_FOUR_COLUMN_COUNT = 7
FIND_FOUR_ROW_COUNT = 6
FIND_FOUR_WIN_LENGTH = 4
FIND_FOUR_WIN_SCORE = 100
FIND_FOUR_LOSS_SCORE = 50
FIND_FOUR_DRAW_SCORE = 50

# Directions: vertical, horizontal, both diagonals.
_WIN_DELTAS: tuple[tuple[int, int], ...] = (
    (0, 1),
    (1, 0),
    (1, 1),
    (1, -1),
)


def parse_find_four_move(move: str) -> tuple[int, int | None] | None:
    """Parse a move token into ``(column, row_or_None)``.

    Accepted forms: ``\"3,5\"``, ``\"3|5\"``, ``\"3 5\"``, bare ``\"3\"``.
    Returns ``None`` when the token is not parseable as integers.
    """
    text = move.strip()
    if not text:
        return None
    for sep in (",", "|", " "):
        if sep in text:
            left, _, right = text.partition(sep)
            try:
                return int(left.strip()), int(right.strip())
            except ValueError:
                return None
    try:
        return int(text), None
    except ValueError:
        return None


def _cell_for_seat(seat_index: int) -> FindFourCell:
    if seat_index == 0:
        return FindFourCell.PLAYER_ONE
    if seat_index == 1:
        return FindFourCell.PLAYER_TWO
    raise ValueError(f"Find Four supports seats 0–1, got {seat_index}")


def _empty_board() -> list[list[int]]:
    """Column-major board: ``board[col][row]`` with row 0 at the top."""
    return [
        [FindFourCell.EMPTY.value for _ in range(FIND_FOUR_ROW_COUNT)]
        for _ in range(FIND_FOUR_COLUMN_COUNT)
    ]


def _board_from_state(state: Mapping[str, object]) -> list[list[int]]:
    raw = state["board"]
    if not isinstance(raw, list) or len(raw) != FIND_FOUR_COLUMN_COUNT:
        raise TypeError("find_four board must be a 7-column list")
    board: list[list[int]] = []
    for column in raw:
        if not isinstance(column, list) or len(column) != FIND_FOUR_ROW_COUNT:
            raise TypeError("find_four column must be a 6-row list")
        board.append([int(cell) for cell in column])
    return board


def _gravity_row(board: Sequence[Sequence[int]], column: int) -> int | None:
    """Lowest empty row in ``column`` (largest index), or ``None`` if full."""
    for row in range(FIND_FOUR_ROW_COUNT - 1, -1, -1):
        if board[column][row] == FindFourCell.EMPTY.value:
            return row
    return None


def _is_valid_drop(
    board: Sequence[Sequence[int]],
    *,
    column: int,
    row: int,
) -> bool:
    if not (0 <= column < FIND_FOUR_COLUMN_COUNT and 0 <= row < FIND_FOUR_ROW_COUNT):
        return False
    if board[column][row] != FindFourCell.EMPTY.value:
        return False
    # Must rest on the floor or on an occupied cell below (row + 1 toward bottom).
    if row == FIND_FOUR_ROW_COUNT - 1:
        return True
    return board[column][row + 1] != FindFourCell.EMPTY.value


def _has_win_from(
    board: Sequence[Sequence[int]],
    *,
    column: int,
    row: int,
    cell: FindFourCell,
) -> bool:
    target = cell.value
    for delta_col, delta_row in _WIN_DELTAS:
        streak = 1
        for direction in (1, -1):
            next_col = column + delta_col * direction
            next_row = row + delta_row * direction
            while (
                0 <= next_col < FIND_FOUR_COLUMN_COUNT
                and 0 <= next_row < FIND_FOUR_ROW_COUNT
                and board[next_col][next_row] == target
            ):
                streak += 1
                if streak >= FIND_FOUR_WIN_LENGTH:
                    return True
                next_col += delta_col * direction
                next_row += delta_row * direction
        if streak >= FIND_FOUR_WIN_LENGTH:
            return True
    return False


def _board_full(board: Sequence[Sequence[int]]) -> bool:
    return all(column[0] != FindFourCell.EMPTY.value for column in board)


def _scores_for_outcome(
    *,
    outcome: FindFourOutcome,
    winner_seat: int | None,
    seat_count: int,
) -> dict[int, int]:
    if outcome is FindFourOutcome.DRAW:
        return {i: FIND_FOUR_DRAW_SCORE for i in range(seat_count)}
    if outcome is FindFourOutcome.WIN and winner_seat is not None:
        return {
            i: (FIND_FOUR_WIN_SCORE if i == winner_seat else FIND_FOUR_LOSS_SCORE)
            for i in range(seat_count)
        }
    return {i: 0 for i in range(seat_count)}


@dataclass
class FindFourMatchRules:
    """Authoritative Find Four rules for two-seat table (or waddle) matches."""

    rules_key: MatchRulesKey = MatchRulesKey.FIND_FOUR
    column_count: int = FIND_FOUR_COLUMN_COUNT
    row_count: int = FIND_FOUR_ROW_COUNT
    win_length: int = FIND_FOUR_WIN_LENGTH

    def initial_state(self, seat_count: int) -> MutableMapping[str, object]:
        if seat_count != 2:
            raise ValueError("Find Four requires exactly 2 seats")
        return {
            "board": _empty_board(),
            "turn": 0,
            "finished": False,
            "winner_seat": None,
            "outcome": FindFourOutcome.ONGOING.value,
            "last_move": None,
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

        parsed = parse_find_four_move(move)
        if parsed is None:
            return MatchInputResult(
                accepted=False,
                reason=MatchFailureKind.INVALID_MOVE,
            )
        column, requested_row = parsed
        board = _board_from_state(state)

        if requested_row is None:
            row = _gravity_row(board, column) if 0 <= column < self.column_count else None
            if row is None:
                return MatchInputResult(
                    accepted=False,
                    reason=MatchFailureKind.INVALID_MOVE,
                )
        else:
            row = requested_row
            if not _is_valid_drop(board, column=column, row=row):
                return MatchInputResult(
                    accepted=False,
                    reason=MatchFailureKind.INVALID_MOVE,
                )

        cell = _cell_for_seat(seat_index)
        board[column][row] = cell.value
        state["board"] = board
        state["last_move"] = (column, row)

        if _has_win_from(board, column=column, row=row, cell=cell):
            state["finished"] = True
            state["winner_seat"] = seat_index
            state["outcome"] = FindFourOutcome.WIN.value
            scores = _scores_for_outcome(
                outcome=FindFourOutcome.WIN,
                winner_seat=seat_index,
                seat_count=2,
            )
            return MatchInputResult(
                accepted=True,
                finished=True,
                state_payload=self.wire_state(state),
                move_args=(seat_index, f"{column},{row}"),
                scores=scores,
            )

        if _board_full(board):
            state["finished"] = True
            state["winner_seat"] = None
            state["outcome"] = FindFourOutcome.DRAW.value
            scores = _scores_for_outcome(
                outcome=FindFourOutcome.DRAW,
                winner_seat=None,
                seat_count=2,
            )
            return MatchInputResult(
                accepted=True,
                finished=True,
                state_payload=self.wire_state(state),
                move_args=(seat_index, f"{column},{row}"),
                scores=scores,
            )

        state["turn"] = 1 - seat_index
        return MatchInputResult(
            accepted=True,
            finished=False,
            state_payload=self.wire_state(state),
            move_args=(seat_index, f"{column},{row}"),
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
        state["outcome"] = FindFourOutcome.WIN.value
        scores = _scores_for_outcome(
            outcome=FindFourOutcome.WIN,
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
        """``(turn, winner_or_-1, board_csv)`` — board is column-major cells."""
        board = _board_from_state(state)
        cells = [str(cell) for column in board for cell in column]
        board_csv = ",".join(cells)
        turn = state["turn"]
        winner = state.get("winner_seat")
        turn_token: object = int(turn) if isinstance(turn, int) else -1
        winner_token: object = int(winner) if isinstance(winner, int) else -1
        return (turn_token, winner_token, board_csv)


__all__ = [
    "FIND_FOUR_COLUMN_COUNT",
    "FIND_FOUR_DRAW_SCORE",
    "FIND_FOUR_LOSS_SCORE",
    "FIND_FOUR_ROW_COUNT",
    "FIND_FOUR_WIN_LENGTH",
    "FIND_FOUR_WIN_SCORE",
    "FindFourMatchRules",
    "parse_find_four_move",
]
