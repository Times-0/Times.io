"""Treasure Hunt :class:`~timesio.domain.match.MatchRules` stub.

Clean-room thin rules for two-seat Cove tables. Behavior oracle: MIT Houdini
``TreasureHuntLogic`` (10×10 dig grid, row/column digs, shared coin settle) +
public CP Protocol wiki — no GPL Timeline source.

Move token: ``right|<index>`` / ``down|<index>`` (also ``movie|direction|index``
Houdini ``zm`` shape). Player 0 digs rows (``right``); player 1 digs columns
(``down``). Digging both axes of a cell reveals treasure. Game ends after
``turns`` digs reach zero; both seats share the winnings score sized for
:class:`~timesio.domain.match.MatchSettler` (÷10).

Full stamp awards / emerald rarity tuning stay deferred. Tests pass an explicit
board via ``initial_state`` override helpers.
"""

from __future__ import annotations

from collections.abc import Mapping, MutableMapping, Sequence
from dataclasses import dataclass

from timesio.domain.match import MatchInputResult
from timesio.enums import (
    MatchFailureKind,
    MatchRulesKey,
    TreasureHuntCell,
    TreasureHuntDirection,
    TreasureHuntOutcome,
)

TREASURE_HUNT_MAP_SIZE = 10
TREASURE_HUNT_TURNS = 12
TREASURE_HUNT_COIN_VALUE = 1
TREASURE_HUNT_GEM_VALUE = 25
TREASURE_HUNT_EMERALD_VALUE = 100
# Shared winnings are already coin-shaped; ×10 so MatchSettler ÷10 restores coins.
TREASURE_HUNT_SCORE_MULTIPLIER = 10
COVE_EXT_ID = 422
TREASURE_HUNT_TABLE_IDS: tuple[int, ...] = tuple(range(300, 308))


def parse_treasure_hunt_move(
    move: str,
) -> tuple[TreasureHuntDirection, int] | None:
    """Parse a Treasure Hunt dig token.

    Accepted forms:
    - ``right|7`` / ``down|3``
    - ``rightbutton7_mc|right|7`` (Houdini ``zm`` movie + direction + spade)
    """
    text = move.strip().lower()
    if not text:
        return None
    parts = [p for p in text.replace(",", "|").replace(" ", "|").split("|") if p]
    if len(parts) == 2:
        direction_token, index_token = parts
    elif len(parts) == 3:
        _movie, direction_token, index_token = parts
    else:
        return None
    try:
        direction = TreasureHuntDirection(direction_token.strip())
        index = int(index_token.strip())
    except (ValueError, KeyError):
        return None
    if index < 0 or index >= TREASURE_HUNT_MAP_SIZE:
        return None
    return direction, index


def _cell_grid(state: Mapping[str, object]) -> list[list[list[int]]]:
    """Return ``[row][col] = [treasure_type, dig_count]``."""
    raw = state["board"]
    if not isinstance(raw, list) or len(raw) != TREASURE_HUNT_MAP_SIZE:
        raise TypeError("treasure board must be a 10×10 list")
    grid: list[list[list[int]]] = []
    for row in raw:
        if not isinstance(row, list) or len(row) != TREASURE_HUNT_MAP_SIZE:
            raise TypeError("treasure board row must have 10 cells")
        cells: list[list[int]] = []
        for cell in row:
            if not isinstance(cell, list) or len(cell) != 2:
                raise TypeError("treasure cell must be [type, digs]")
            cells.append([int(cell[0]), int(cell[1])])
        grid.append(cells)
    return grid


def _default_board() -> list[list[list[int]]]:
    """Deterministic stub board (no RNG): coins on the diagonal, one gem, one emerald."""
    board = [
        [[TreasureHuntCell.NONE.value, 0] for _ in range(TREASURE_HUNT_MAP_SIZE)]
        for _ in range(TREASURE_HUNT_MAP_SIZE)
    ]
    for i in range(TREASURE_HUNT_MAP_SIZE):
        board[i][i] = [TreasureHuntCell.COIN.value, 0]
    # 2×2 gem at (1,2); pieces fill the other three cells.
    board[1][2] = [TreasureHuntCell.GEM.value, 0]
    board[1][3] = [TreasureHuntCell.GEM_PIECE.value, 0]
    board[2][2] = [TreasureHuntCell.GEM_PIECE.value, 0]
    board[2][3] = [TreasureHuntCell.GEM_PIECE.value, 0]
    # Emerald at (5,5) — overlaps diagonal coin; emerald wins for stub clarity.
    board[5][5] = [TreasureHuntCell.EMERALD.value, 0]
    board[5][6] = [TreasureHuntCell.GEM_PIECE.value, 0]
    board[6][5] = [TreasureHuntCell.GEM_PIECE.value, 0]
    board[6][6] = [TreasureHuntCell.GEM_PIECE.value, 0]
    return board


def _gem_anchor(
    board: Sequence[Sequence[Sequence[int]]],
    row: int,
    col: int,
) -> tuple[int, int] | None:
    treasure = board[row][col][0]
    if treasure in (TreasureHuntCell.GEM.value, TreasureHuntCell.EMERALD.value):
        return row, col
    if treasure != TreasureHuntCell.GEM_PIECE.value:
        return None
    for dr, dc in ((-1, 0), (0, -1), (-1, -1)):
        r, c = row + dr, col + dc
        if 0 <= r < TREASURE_HUNT_MAP_SIZE and 0 <= c < TREASURE_HUNT_MAP_SIZE:
            anchor = board[r][c][0]
            if anchor in (TreasureHuntCell.GEM.value, TreasureHuntCell.EMERALD.value):
                return r, c
    return None


def _is_gem_uncovered(board: Sequence[Sequence[Sequence[int]]], row: int, col: int) -> bool:
    if row >= TREASURE_HUNT_MAP_SIZE - 1 or col >= TREASURE_HUNT_MAP_SIZE - 1:
        return False
    return all(
        board[row + dr][col + dc][1] >= 2
        for dr, dc in ((0, 0), (0, 1), (1, 0), (1, 1))
    )


def _dig_cell(
    board: list[list[list[int]]],
    row: int,
    col: int,
    *,
    coins: list[int],
    gems: list[int],
    emerald: list[int],
    counted_gems: set[str],
) -> None:
    board[row][col][1] += 1
    treasure, digs = board[row][col]
    if digs != 2:
        return
    if treasure == TreasureHuntCell.COIN.value:
        coins[0] += 1
        return
    anchor = _gem_anchor(board, row, col)
    if anchor is None:
        return
    ar, ac = anchor
    if not _is_gem_uncovered(board, ar, ac):
        return
    anchor_type = board[ar][ac][0]
    key = f"{ar},{ac}"
    if key in counted_gems:
        return
    counted_gems.add(key)
    if anchor_type == TreasureHuntCell.GEM.value:
        gems[0] += 1
    elif anchor_type == TreasureHuntCell.EMERALD.value:
        emerald[0] = 1


def _winnings_coins(*, coins: int, gems: int, emerald: int) -> int:
    return (
        coins * TREASURE_HUNT_COIN_VALUE
        + gems * TREASURE_HUNT_GEM_VALUE
        + emerald * TREASURE_HUNT_EMERALD_VALUE
    )


def _as_int(value: object, default: int = 0) -> int:
    if isinstance(value, bool):
        return int(value)
    if isinstance(value, int):
        return value
    if isinstance(value, float):
        return int(value)
    if isinstance(value, str) and value.strip():
        try:
            return int(value)
        except ValueError:
            return default
    return default


def _direction_for_seat(seat_index: int) -> TreasureHuntDirection:
    if seat_index == 0:
        return TreasureHuntDirection.RIGHT
    if seat_index == 1:
        return TreasureHuntDirection.DOWN
    raise ValueError(f"Treasure Hunt supports seats 0–1, got {seat_index}")


@dataclass
class TreasureHuntMatchRules:
    """Thin Treasure Hunt rules: alternating row/column digs → shared settle."""

    rules_key: MatchRulesKey = MatchRulesKey.TREASURE_HUNT
    map_size: int = TREASURE_HUNT_MAP_SIZE
    starting_turns: int = TREASURE_HUNT_TURNS

    def initial_state(self, seat_count: int) -> MutableMapping[str, object]:
        if seat_count != 2:
            raise ValueError("Treasure Hunt requires exactly 2 seats")
        board = _default_board()
        coins_hidden = sum(
            1
            for row in board
            for cell in row
            if cell[0] == TreasureHuntCell.COIN.value
        )
        gems_hidden = sum(
            1
            for row in board
            for cell in row
            if cell[0] in (TreasureHuntCell.GEM.value, TreasureHuntCell.EMERALD.value)
        )
        return {
            "board": board,
            "turn": 0,
            "turns_left": self.starting_turns,
            "coins_found": 0,
            "gems_found": 0,
            "emerald_found": 0,
            "counted_gems": [],
            "dug_rows": [],
            "dug_cols": [],
            "coins_hidden": coins_hidden,
            "gems_hidden": gems_hidden,
            "finished": False,
            "outcome": TreasureHuntOutcome.ONGOING.value,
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

        parsed = parse_treasure_hunt_move(move)
        if parsed is None:
            return MatchInputResult(
                accepted=False,
                reason=MatchFailureKind.INVALID_MOVE,
            )
        direction, index = parsed
        expected = _direction_for_seat(seat_index)
        if direction is not expected:
            return MatchInputResult(
                accepted=False,
                reason=MatchFailureKind.INVALID_MOVE,
            )

        dug_rows = state["dug_rows"]
        dug_cols = state["dug_cols"]
        if not isinstance(dug_rows, list) or not isinstance(dug_cols, list):
            raise TypeError("treasure dug lists must be lists")
        if direction is TreasureHuntDirection.RIGHT:
            if index in dug_rows:
                return MatchInputResult(
                    accepted=False,
                    reason=MatchFailureKind.INVALID_MOVE,
                )
            dug_rows.append(index)
            state["dug_rows"] = dug_rows
        else:
            if index in dug_cols:
                return MatchInputResult(
                    accepted=False,
                    reason=MatchFailureKind.INVALID_MOVE,
                )
            dug_cols.append(index)
            state["dug_cols"] = dug_cols

        board = _cell_grid(state)
        coins = [_as_int(state.get("coins_found", 0))]
        gems = [_as_int(state.get("gems_found", 0))]
        emerald = [_as_int(state.get("emerald_found", 0))]
        counted_raw = state.get("counted_gems", [])
        if not isinstance(counted_raw, list):
            raise TypeError("treasure counted_gems must be a list")
        counted_gems = {str(item) for item in counted_raw}

        if direction is TreasureHuntDirection.RIGHT:
            for col in range(TREASURE_HUNT_MAP_SIZE):
                _dig_cell(
                    board,
                    index,
                    col,
                    coins=coins,
                    gems=gems,
                    emerald=emerald,
                    counted_gems=counted_gems,
                )
        else:
            for row in range(TREASURE_HUNT_MAP_SIZE):
                _dig_cell(
                    board,
                    row,
                    index,
                    coins=coins,
                    gems=gems,
                    emerald=emerald,
                    counted_gems=counted_gems,
                )

        state["board"] = board
        state["coins_found"] = coins[0]
        state["gems_found"] = gems[0]
        state["emerald_found"] = emerald[0]
        state["counted_gems"] = sorted(counted_gems)
        turns_left = _as_int(state["turns_left"]) - 1
        state["turns_left"] = turns_left
        state["turn"] = 1 - seat_index

        movie = f"{direction.value}button{index}_mc"
        winnings = _winnings_coins(coins=coins[0], gems=gems[0], emerald=emerald[0])
        shared_score = winnings * TREASURE_HUNT_SCORE_MULTIPLIER

        if turns_left <= 0:
            state["finished"] = True
            state["outcome"] = TreasureHuntOutcome.FINISHED.value
            scores = {0: shared_score, 1: shared_score}
            return MatchInputResult(
                accepted=True,
                finished=True,
                state_payload=self.wire_state(state),
                move_args=(seat_index, movie, direction.value, index),
                scores=scores,
            )

        return MatchInputResult(
            accepted=True,
            finished=False,
            state_payload=self.wire_state(state),
            move_args=(seat_index, movie, direction.value, index),
            scores={0: shared_score, 1: shared_score},
        )

    def forfeit(
        self,
        state: MutableMapping[str, object],
        *,
        seat_index: int,
        penguin_id: int,
    ) -> MatchInputResult:
        del penguin_id
        winnings = _winnings_coins(
            coins=_as_int(state.get("coins_found", 0)),
            gems=_as_int(state.get("gems_found", 0)),
            emerald=_as_int(state.get("emerald_found", 0)),
        )
        shared_score = winnings * TREASURE_HUNT_SCORE_MULTIPLIER
        state["finished"] = True
        state["outcome"] = TreasureHuntOutcome.FINISHED.value
        # Remaining player keeps the shared pot; forfeiter scores 0.
        other = 1 - seat_index if seat_index in (0, 1) else 0
        scores = {0: 0, 1: 0}
        scores[other] = shared_score
        return MatchInputResult(
            accepted=True,
            finished=True,
            state_payload=self.wire_state(state),
            move_args=(seat_index, 0),
            scores=scores,
        )

    def wire_state(self, state: Mapping[str, object]) -> tuple[object, ...]:
        """Houdini-shaped compact payload for ``gz`` stubs."""
        board = _cell_grid(state)
        flat = ",".join(str(cell[0]) for row in board for cell in row)
        return (
            TREASURE_HUNT_MAP_SIZE,
            TREASURE_HUNT_MAP_SIZE,
            _as_int(state.get("coins_hidden", 0)),
            _as_int(state.get("gems_hidden", 0)),
            _as_int(state.get("turns_left", 0)),
            TREASURE_HUNT_GEM_VALUE,
            TREASURE_HUNT_COIN_VALUE,
            flat,
            _as_int(state.get("coins_found", 0)),
            _as_int(state.get("gems_found", 0)),
            _as_int(state.get("emerald_found", 0)),
        )


__all__ = [
    "COVE_EXT_ID",
    "TREASURE_HUNT_COIN_VALUE",
    "TREASURE_HUNT_EMERALD_VALUE",
    "TREASURE_HUNT_GEM_VALUE",
    "TREASURE_HUNT_MAP_SIZE",
    "TREASURE_HUNT_SCORE_MULTIPLIER",
    "TREASURE_HUNT_TABLE_IDS",
    "TREASURE_HUNT_TURNS",
    "TreasureHuntMatchRules",
    "parse_treasure_hunt_move",
]
