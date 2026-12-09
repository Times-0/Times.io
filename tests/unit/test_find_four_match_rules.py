"""Find Four MatchRules: win / draw / illegal / forfeit + table binding."""

from __future__ import annotations

import pytest

from timesio.domain.extensions import build_default_module_registry
from timesio.domain.match import StubMatchRules, WaddleDefinition, get_match_rules
from timesio.domain.match_rules.find_four import (
    FIND_FOUR_COLUMN_COUNT,
    FIND_FOUR_DRAW_SCORE,
    FIND_FOUR_LOSS_SCORE,
    FIND_FOUR_ROW_COUNT,
    FIND_FOUR_WIN_SCORE,
    FindFourMatchRules,
    parse_find_four_move,
)
from timesio.domain.player import PlayerRuntime
from timesio.domain.session import memory_session
from timesio.domain.world import WorldEngine
from timesio.enums import (
    FindFourCell,
    FindFourOutcome,
    MatchFailureKind,
    MatchKind,
    MatchRulesKey,
)
from timesio.errors import MatchError


def test_parse_find_four_move_forms() -> None:
    assert parse_find_four_move("3,5") == (3, 5)
    assert parse_find_four_move("3|5") == (3, 5)
    assert parse_find_four_move("3 5") == (3, 5)
    assert parse_find_four_move("3") == (3, None)
    assert parse_find_four_move("") is None
    assert parse_find_four_move("x,y") is None


def test_illegal_moves_rejected() -> None:
    rules = FindFourMatchRules()
    state = rules.initial_state(2)

    wrong_turn = rules.apply_input(state, seat_index=1, penguin_id=2, move="0")
    assert wrong_turn.accepted is False
    assert wrong_turn.reason is MatchFailureKind.NOT_YOUR_TURN

    bad_token = rules.apply_input(state, seat_index=0, penguin_id=1, move="nope")
    assert bad_token.accepted is False
    assert bad_token.reason is MatchFailureKind.INVALID_MOVE

    out_of_bounds = rules.apply_input(state, seat_index=0, penguin_id=1, move="9")
    assert out_of_bounds.accepted is False
    assert out_of_bounds.reason is MatchFailureKind.INVALID_MOVE

    floating = rules.apply_input(state, seat_index=0, penguin_id=1, move="0,4")
    assert floating.accepted is False
    assert floating.reason is MatchFailureKind.INVALID_MOVE


def test_gravity_drop_and_vertical_win() -> None:
    rules = FindFourMatchRules()
    state = rules.initial_state(2)

    for height in range(3):
        drop = rules.apply_input(state, seat_index=0, penguin_id=1, move="0")
        assert drop.accepted is True
        assert drop.finished is False
        assert state["board"][0][FIND_FOUR_ROW_COUNT - 1 - height] == FindFourCell.PLAYER_ONE
        other = rules.apply_input(state, seat_index=1, penguin_id=2, move="1")
        assert other.accepted is True

    win = rules.apply_input(state, seat_index=0, penguin_id=1, move="0")
    assert win.accepted is True
    assert win.finished is True
    assert state["outcome"] == FindFourOutcome.WIN.value
    assert state["winner_seat"] == 0
    assert win.scores[0] == FIND_FOUR_WIN_SCORE
    assert win.scores[1] == FIND_FOUR_LOSS_SCORE
    assert win.move_args == (0, "0,2")

    after = rules.apply_input(state, seat_index=1, penguin_id=2, move="2")
    assert after.accepted is False
    assert after.reason is MatchFailureKind.WRONG_PHASE


def test_horizontal_win_with_explicit_row() -> None:
    rules = FindFourMatchRules()
    state = rules.initial_state(2)
    for col in range(3):
        assert rules.apply_input(state, seat_index=0, penguin_id=1, move=f"{col},5").accepted
        assert rules.apply_input(state, seat_index=1, penguin_id=2, move=f"{col},4").accepted

    win = rules.apply_input(state, seat_index=0, penguin_id=1, move="3,5")
    assert win.finished is True
    assert state["winner_seat"] == 0


def test_diagonal_win() -> None:
    """Rising diagonal for seat 0: (0,5) (1,4) (2,3) (3,2)."""
    rules = FindFourMatchRules()
    state = rules.initial_state(2)
    # P2 places gravity supports under the diagonal; P1 fillers stay off the line.
    plan = [
        (0, "0,5"),
        (1, "1,5"),
        (0, "6,5"),
        (1, "2,5"),
        (0, "6,4"),
        (1, "2,4"),
        (0, "1,4"),
        (1, "3,5"),
        (0, "5,5"),
        (1, "3,4"),
        (0, "2,3"),
        (1, "3,3"),
        (0, "3,2"),
    ]
    last = None
    for seat, move in plan:
        last = rules.apply_input(state, seat_index=seat, penguin_id=seat + 1, move=move)
        assert last.accepted, (seat, move, last.reason)
    assert last is not None
    assert last.finished is True
    assert state["winner_seat"] == 0
    assert state["outcome"] == FindFourOutcome.WIN.value


def test_draw_when_board_full_without_winner() -> None:
    """Nearly full board with no four-in-a-row; last drop draws."""
    rules = FindFourMatchRules()
    state = rules.initial_state(2)
    # bottom→top cell values per column (row 5 … row 0). Top of col 6 left empty.
    # Pattern avoids four identical cells in any line before the final drop.
    columns_bottom_up = [
        [1, 1, 2, 2, 1, 1],
        [2, 2, 1, 1, 2, 2],
        [1, 1, 2, 2, 1, 1],
        [2, 2, 1, 1, 2, 2],
        [1, 1, 2, 2, 1, 1],
        [2, 2, 1, 1, 2, 2],
        [1, 1, 2, 2, 1, 0],
    ]
    board = state["board"]
    assert isinstance(board, list)
    for col, bottom_up in enumerate(columns_bottom_up):
        for row_from_bottom, cell in enumerate(bottom_up):
            row = FIND_FOUR_ROW_COUNT - 1 - row_from_bottom
            board[col][row] = cell

    state["turn"] = 0
    result = rules.apply_input(state, seat_index=0, penguin_id=1, move="6,0")
    assert result.accepted is True
    assert result.finished is True
    assert state["outcome"] == FindFourOutcome.DRAW.value
    assert state["winner_seat"] is None
    assert result.scores[0] == FIND_FOUR_DRAW_SCORE
    assert result.scores[1] == FIND_FOUR_DRAW_SCORE


def test_forfeit_awards_opponent() -> None:
    rules = FindFourMatchRules()
    state = rules.initial_state(2)
    rules.apply_input(state, seat_index=0, penguin_id=1, move="0")
    result = rules.forfeit(state, seat_index=0, penguin_id=1)
    assert result.finished is True
    assert state["winner_seat"] == 1
    assert result.scores[0] == 0
    assert result.scores[1] == FIND_FOUR_WIN_SCORE


def test_wire_state_shape() -> None:
    rules = FindFourMatchRules()
    state = rules.initial_state(2)
    rules.apply_input(state, seat_index=0, penguin_id=1, move="0,5")
    turn, winner, board_csv = rules.wire_state(state)
    assert turn == 1
    assert winner == -1
    assert isinstance(board_csv, str)
    cells = board_csv.split(",")
    assert len(cells) == FIND_FOUR_COLUMN_COUNT * FIND_FOUR_ROW_COUNT
    assert cells[5] == str(FindFourCell.PLAYER_ONE.value)


def test_registry_exposes_find_four_and_stub_default() -> None:
    from timesio.domain.extensions import unwrap_match_rules

    registry = build_default_module_registry(freeze=True)
    assert registry.has_match_rules(MatchRulesKey.FIND_FOUR.value)
    assert registry.has_match_rules(MatchRulesKey.STUB.value)
    assert "timesio.match.rules.find_four" in registry.module_ids()
    assert isinstance(
        unwrap_match_rules(registry.get_match_rules(MatchRulesKey.FIND_FOUR.value)),
        FindFourMatchRules,
    )
    assert isinstance(registry.get_match_rules("missing"), StubMatchRules)
    assert isinstance(
        unwrap_match_rules(get_match_rules(MatchRulesKey.FIND_FOUR.value)),
        FindFourMatchRules,
    )


def test_coffee_shop_tables_bind_find_four() -> None:
    from timesio.domain.extensions import unwrap_match_rules

    engine = WorldEngine(world_id="1", capacity=20)
    assert engine.tables is not None
    for table_id in (1, 2):
        table = engine.tables.get(table_id)
        assert table is not None
        assert table.definition.rules_key == MatchRulesKey.FIND_FOUR.value
        assert table.rules_key == MatchRulesKey.FIND_FOUR.value
        assert isinstance(unwrap_match_rules(table.rules), FindFourMatchRules)


def test_default_waddle_still_stub() -> None:
    from timesio.domain.extensions import unwrap_match_rules

    engine = WorldEngine(world_id="1", capacity=20)
    assert engine.matches is not None
    match = engine.matches.get(1)
    assert match is not None
    assert match.definition.rules_key == MatchRulesKey.STUB.value
    assert isinstance(unwrap_match_rules(match.rules), StubMatchRules)


@pytest.mark.asyncio
async def test_find_four_via_match_service_settle() -> None:
    engine = WorldEngine(world_id="2", capacity=20, seed_builtin_waddles=False)
    assert engine.matches is not None
    engine.matches.register(
        WaddleDefinition(
            waddle_id=51,
            room_ext_id=100,
            seat_count=2,
            kind=MatchKind.WADDLE,
            arena_ext_id=900,
            rules_key=MatchRulesKey.FIND_FOUR.value,
        )
    )
    a = memory_session("a2", PlayerRuntime(penguin_id=10, nickname="a"))
    b = memory_session("b2", PlayerRuntime(penguin_id=20, nickname="b"))
    await engine.attach_session(a, a.player)  # type: ignore[arg-type]
    await engine.attach_session(b, b.player)  # type: ignore[arg-type]
    await engine.rooms.join(a, 100)
    await engine.rooms.join(b, 100)
    await engine.matches.join_waddle(a, 51)
    await engine.matches.join_waddle(b, 51)

    for _ in range(3):
        move_a = await engine.matches.apply_move(a, "0")
        assert not isinstance(move_a, MatchError)
        assert move_a.input.finished is False
        move_b = await engine.matches.apply_move(b, "1")
        assert not isinstance(move_b, MatchError)
        assert move_b.input.finished is False

    final = await engine.matches.apply_move(a, "0")
    assert not isinstance(final, MatchError)
    assert final.input.finished is True
    assert final.settled
    # WIN_SCORE 100 → 10 coins; LOSS 50 → 5 coins via MatchSettler ÷10.
    assert await engine.economy.balance(10) == 10
    assert await engine.economy.balance(20) == 5


def test_requires_two_seats() -> None:
    rules = FindFourMatchRules()
    with pytest.raises(ValueError, match="exactly 2"):
        rules.initial_state(3)
