"""Mancala MatchRules: sow / capture / free turn / win / draw / forfeit + table binding."""

from __future__ import annotations

import pytest

from timesio.domain.extensions import build_default_module_registry
from timesio.domain.match import StubMatchRules, WaddleDefinition, get_match_rules
from timesio.domain.match_rules.find_four import FindFourMatchRules
from timesio.domain.match_rules.mancala import (
    MANCALA_BOARD_SIZE,
    MANCALA_DRAW_SCORE,
    MANCALA_LOSS_SCORE,
    MANCALA_STORE_SEAT_ONE,
    MANCALA_STORE_SEAT_ZERO,
    MANCALA_WIN_SCORE,
    MancalaMatchRules,
    parse_mancala_move,
)
from timesio.domain.player import PlayerRuntime
from timesio.domain.session import memory_session
from timesio.domain.world import WorldEngine
from timesio.enums import (
    MancalaMoveFlag,
    MancalaOutcome,
    MatchFailureKind,
    MatchKind,
    MatchRulesKey,
)
from timesio.errors import MatchError


def test_parse_mancala_move() -> None:
    assert parse_mancala_move("3") == 3
    assert parse_mancala_move(" 12 ") == 12
    assert parse_mancala_move("") is None
    assert parse_mancala_move("nope") is None


def test_illegal_moves_rejected() -> None:
    rules = MancalaMatchRules()
    state = rules.initial_state(2)

    wrong_turn = rules.apply_input(state, seat_index=1, penguin_id=2, move="7")
    assert wrong_turn.accepted is False
    assert wrong_turn.reason is MatchFailureKind.NOT_YOUR_TURN

    bad_token = rules.apply_input(state, seat_index=0, penguin_id=1, move="x")
    assert bad_token.accepted is False
    assert bad_token.reason is MatchFailureKind.INVALID_MOVE

    opponent_pit = rules.apply_input(state, seat_index=0, penguin_id=1, move="7")
    assert opponent_pit.accepted is False
    assert opponent_pit.reason is MatchFailureKind.INVALID_MOVE

    store = rules.apply_input(state, seat_index=0, penguin_id=1, move="6")
    assert store.accepted is False
    assert store.reason is MatchFailureKind.INVALID_MOVE

    board = state["board"]
    assert isinstance(board, list)
    board[0] = 0
    empty = rules.apply_input(state, seat_index=0, penguin_id=1, move="0")
    assert empty.accepted is False
    assert empty.reason is MatchFailureKind.INVALID_MOVE


def test_simple_sow_switches_turn() -> None:
    rules = MancalaMatchRules()
    state = rules.initial_state(2)
    result = rules.apply_input(state, seat_index=0, penguin_id=1, move="0")
    assert result.accepted is True
    assert result.finished is False
    board = state["board"]
    assert isinstance(board, list)
    assert board[0] == 0
    assert board[1] == 5
    assert board[2] == 5
    assert board[3] == 5
    assert board[4] == 5
    assert board[5] == 4
    assert board[MANCALA_STORE_SEAT_ZERO] == 0
    assert state["turn"] == 1
    assert result.move_args == (0, 0, "")


def test_free_turn_keeps_seat() -> None:
    """Seat 0 sowing pit 2 (4 stones) lands last in store 6 → free turn."""
    rules = MancalaMatchRules()
    state = rules.initial_state(2)
    result = rules.apply_input(state, seat_index=0, penguin_id=1, move="2")
    assert result.accepted is True
    assert result.finished is False
    assert state["turn"] == 0
    assert state["last_flag"] == MancalaMoveFlag.FREE_TURN.value
    assert result.move_args == (0, 2, MancalaMoveFlag.FREE_TURN.value)
    board = state["board"]
    assert isinstance(board, list)
    assert board[2] == 0
    assert board[MANCALA_STORE_SEAT_ZERO] == 1


def test_capture_from_empty_own_pit() -> None:
    """Last stone into empty own pit 3 with stones in opposite 9."""
    rules = MancalaMatchRules()
    state = rules.initial_state(2)
    board = state["board"]
    assert isinstance(board, list)
    for pit in range(MANCALA_BOARD_SIZE):
        board[pit] = 0
    board[2] = 1
    board[3] = 0
    board[4] = 2  # keep seat 0 non-empty after capture so game continues
    board[9] = 3  # opposite of 3
    board[MANCALA_STORE_SEAT_ZERO] = 2
    board[7] = 4  # keep seat 1 playable so game does not end

    result = rules.apply_input(state, seat_index=0, penguin_id=1, move="2")
    assert result.accepted is True
    assert result.finished is False
    assert result.move_args == (0, 2, MancalaMoveFlag.CAPTURE.value)
    board = state["board"]
    assert isinstance(board, list)
    assert board[2] == 0
    assert board[3] == 0
    assert board[9] == 0
    assert board[MANCALA_STORE_SEAT_ZERO] == 2 + 3 + 1
    assert state["turn"] == 1


def test_win_when_side_cleared() -> None:
    """Last stone from pit 5 into store clears seat 0 side → settle."""
    rules = MancalaMatchRules()
    state = rules.initial_state(2)
    board = state["board"]
    assert isinstance(board, list)
    for pit in range(MANCALA_BOARD_SIZE):
        board[pit] = 0
    board[5] = 1
    # After move seat0=31; seat1 remaining+store=27 → seat0 wins.
    board[MANCALA_STORE_SEAT_ZERO] = 30
    board[MANCALA_STORE_SEAT_ONE] = 10
    board[7] = 5
    board[8] = 5
    board[9] = 7

    result = rules.apply_input(state, seat_index=0, penguin_id=1, move="5")
    assert result.accepted is True
    assert result.finished is True
    assert state["outcome"] == MancalaOutcome.WIN.value
    assert state["winner_seat"] == 0
    assert result.scores[0] == MANCALA_WIN_SCORE
    assert result.scores[1] == MANCALA_LOSS_SCORE
    board = state["board"]
    assert isinstance(board, list)
    # Remaining stones swept into stores.
    assert board[7] == 0
    assert board[MANCALA_STORE_SEAT_ONE] == 10 + 5 + 5 + 7


def test_draw_when_totals_equal() -> None:
    rules = MancalaMatchRules()
    state = rules.initial_state(2)
    board = state["board"]
    assert isinstance(board, list)
    for pit in range(MANCALA_BOARD_SIZE):
        board[pit] = 0
    board[5] = 1
    # After move: seat0 total = 23+1 = 24; seat1 = 20+4 = 24.
    board[MANCALA_STORE_SEAT_ZERO] = 23
    board[MANCALA_STORE_SEAT_ONE] = 20
    board[7] = 4

    result = rules.apply_input(state, seat_index=0, penguin_id=1, move="5")
    assert result.accepted is True
    assert result.finished is True
    assert state["outcome"] == MancalaOutcome.DRAW.value
    assert state["winner_seat"] is None
    assert result.scores[0] == MANCALA_DRAW_SCORE
    assert result.scores[1] == MANCALA_DRAW_SCORE


def test_forfeit_awards_opponent() -> None:
    rules = MancalaMatchRules()
    state = rules.initial_state(2)
    rules.apply_input(state, seat_index=0, penguin_id=1, move="0")
    result = rules.forfeit(state, seat_index=0, penguin_id=1)
    assert result.finished is True
    assert state["winner_seat"] == 1
    assert result.scores[0] == 0
    assert result.scores[1] == MANCALA_WIN_SCORE


def test_wire_state_shape() -> None:
    rules = MancalaMatchRules()
    state = rules.initial_state(2)
    rules.apply_input(state, seat_index=0, penguin_id=1, move="0")
    turn, winner, board_csv = rules.wire_state(state)
    assert turn == 1
    assert winner == -1
    assert isinstance(board_csv, str)
    cells = board_csv.split(",")
    assert len(cells) == MANCALA_BOARD_SIZE
    assert cells[0] == "0"


def test_registry_exposes_mancala_alongside_siblings() -> None:
    from timesio.domain.extensions import unwrap_match_rules

    registry = build_default_module_registry(freeze=True)
    assert registry.has_match_rules(MatchRulesKey.MANCALA.value)
    assert registry.has_match_rules(MatchRulesKey.FIND_FOUR.value)
    assert registry.has_match_rules(MatchRulesKey.CARD_JITSU.value)
    assert registry.has_match_rules(MatchRulesKey.STUB.value)
    assert "timesio.match.rules.mancala" in registry.module_ids()
    assert isinstance(
        unwrap_match_rules(registry.get_match_rules(MatchRulesKey.MANCALA.value)),
        MancalaMatchRules,
    )
    assert isinstance(registry.get_match_rules("missing"), StubMatchRules)
    assert isinstance(
        unwrap_match_rules(get_match_rules(MatchRulesKey.MANCALA.value)),
        MancalaMatchRules,
    )


def test_book_room_tables_bind_mancala() -> None:
    from timesio.domain.extensions import unwrap_match_rules

    engine = WorldEngine(world_id="1", capacity=20)
    assert engine.tables is not None
    for table_id in range(100, 105):
        table = engine.tables.get(table_id)
        assert table is not None
        assert table.definition.rules_key == MatchRulesKey.MANCALA.value
        assert table.rules_key == MatchRulesKey.MANCALA.value
        assert isinstance(unwrap_match_rules(table.rules), MancalaMatchRules)


def test_coffee_shop_still_find_four_and_waddle_stub() -> None:
    from timesio.domain.extensions import unwrap_match_rules

    engine = WorldEngine(world_id="1", capacity=20)
    assert engine.tables is not None
    assert isinstance(
        unwrap_match_rules(engine.tables.get(1).rules),
        FindFourMatchRules,
    )
    assert engine.matches is not None
    match = engine.matches.get(1)
    assert match is not None
    assert match.definition.rules_key == MatchRulesKey.STUB.value
    assert isinstance(unwrap_match_rules(match.rules), StubMatchRules)


@pytest.mark.asyncio
async def test_mancala_via_match_service_settle() -> None:
    engine = WorldEngine(world_id="2", capacity=20, seed_builtin_waddles=False)
    assert engine.matches is not None
    engine.matches.register(
        WaddleDefinition(
            waddle_id=61,
            room_ext_id=100,
            seat_count=2,
            kind=MatchKind.WADDLE,
            arena_ext_id=900,
            rules_key=MatchRulesKey.MANCALA.value,
        )
    )
    a = memory_session("a2", PlayerRuntime(penguin_id=10, nickname="a"))
    b = memory_session("b2", PlayerRuntime(penguin_id=20, nickname="b"))
    await engine.attach_session(a, a.player)  # type: ignore[arg-type]
    await engine.attach_session(b, b.player)  # type: ignore[arg-type]
    await engine.rooms.join(a, 100)
    await engine.rooms.join(b, 100)
    await engine.matches.join_waddle(a, 61)
    await engine.matches.join_waddle(b, 61)

    match = engine.matches.get(61)
    assert match is not None
    assert match.state is not None
    board = match.state["board"]
    assert isinstance(board, list)
    for pit in range(MANCALA_BOARD_SIZE):
        board[pit] = 0
    board[5] = 1
    board[MANCALA_STORE_SEAT_ZERO] = 30
    board[MANCALA_STORE_SEAT_ONE] = 10
    board[7] = 5
    board[8] = 5
    board[9] = 7
    match.state["turn"] = 0

    final = await engine.matches.apply_move(a, "5")
    assert not isinstance(final, MatchError)
    assert final.input.finished is True
    assert final.settled
    assert await engine.economy.balance(10) == 10
    assert await engine.economy.balance(20) == 5


def test_requires_two_seats() -> None:
    rules = MancalaMatchRules()
    with pytest.raises(ValueError, match="exactly 2"):
        rules.initial_state(3)
