"""Treasure Hunt MatchRules stub: dig / turn / settle + Cove table binding."""

from __future__ import annotations

import pytest

from timesio.domain.extensions import build_default_module_registry, unwrap_match_rules
from timesio.domain.match import StubMatchRules, WaddleDefinition, get_match_rules
from timesio.domain.match_rules.find_four import FindFourMatchRules
from timesio.domain.match_rules.mancala import MancalaMatchRules
from timesio.domain.match_rules.treasure_hunt import (
    COVE_EXT_ID,
    TREASURE_HUNT_SCORE_MULTIPLIER,
    TREASURE_HUNT_TABLE_IDS,
    TREASURE_HUNT_TURNS,
    TreasureHuntMatchRules,
    parse_treasure_hunt_move,
)
from timesio.domain.player import PlayerRuntime
from timesio.domain.session import memory_session
from timesio.domain.world import WorldEngine
from timesio.enums import (
    MatchFailureKind,
    MatchKind,
    MatchRulesKey,
    TreasureHuntDirection,
)
from timesio.errors import MatchError


def test_parse_treasure_hunt_move() -> None:
    assert parse_treasure_hunt_move("right|7") == (TreasureHuntDirection.RIGHT, 7)
    assert parse_treasure_hunt_move("down|3") == (TreasureHuntDirection.DOWN, 3)
    assert parse_treasure_hunt_move("rightbutton7_mc|right|7") == (
        TreasureHuntDirection.RIGHT,
        7,
    )
    assert parse_treasure_hunt_move("") is None
    assert parse_treasure_hunt_move("right|99") is None
    assert parse_treasure_hunt_move("sideways|1") is None


def test_illegal_moves_rejected() -> None:
    rules = TreasureHuntMatchRules()
    state = rules.initial_state(2)

    wrong_turn = rules.apply_input(state, seat_index=1, penguin_id=2, move="down|0")
    assert wrong_turn.accepted is False
    assert wrong_turn.reason is MatchFailureKind.NOT_YOUR_TURN

    wrong_dir = rules.apply_input(state, seat_index=0, penguin_id=1, move="down|0")
    assert wrong_dir.accepted is False
    assert wrong_dir.reason is MatchFailureKind.INVALID_MOVE

    bad = rules.apply_input(state, seat_index=0, penguin_id=1, move="x")
    assert bad.accepted is False


def test_dig_switches_turn_and_counts_coin() -> None:
    rules = TreasureHuntMatchRules()
    state = rules.initial_state(2)
    # Force a known coin at (0,0); dig row 0 then col 0 to uncover.
    result = rules.apply_input(state, seat_index=0, penguin_id=1, move="right|0")
    assert result.accepted is True
    assert result.finished is False
    assert state["turn"] == 1
    assert state["turns_left"] == TREASURE_HUNT_TURNS - 1

    second = rules.apply_input(state, seat_index=1, penguin_id=2, move="down|0")
    assert second.accepted is True
    assert state["coins_found"] >= 1


def test_duplicate_row_rejected() -> None:
    rules = TreasureHuntMatchRules()
    state = rules.initial_state(2)
    rules.apply_input(state, seat_index=0, penguin_id=1, move="right|0")
    rules.apply_input(state, seat_index=1, penguin_id=2, move="down|0")
    again = rules.apply_input(state, seat_index=0, penguin_id=1, move="right|0")
    assert again.accepted is False
    assert again.reason is MatchFailureKind.INVALID_MOVE


def test_turns_exhaust_finishes_shared() -> None:
    rules = TreasureHuntMatchRules()
    state = rules.initial_state(2)
    state["turns_left"] = 1
    result = rules.apply_input(state, seat_index=0, penguin_id=1, move="right|1")
    assert result.accepted is True
    assert result.finished is True
    assert result.scores[0] == result.scores[1]
    assert result.scores[0] % TREASURE_HUNT_SCORE_MULTIPLIER == 0


def test_forfeit_awards_opponent() -> None:
    rules = TreasureHuntMatchRules()
    state = rules.initial_state(2)
    state["coins_found"] = 4
    result = rules.forfeit(state, seat_index=0, penguin_id=1)
    assert result.finished is True
    assert result.scores[0] == 0
    assert result.scores[1] == 4 * TREASURE_HUNT_SCORE_MULTIPLIER


def test_registry_and_cove_tables_bind() -> None:
    registry = build_default_module_registry(freeze=True)
    assert registry.has_match_rules(MatchRulesKey.TREASURE_HUNT.value)
    assert registry.has_match_rules(MatchRulesKey.MANCALA.value)
    assert "timesio.match.rules.treasure_hunt" in registry.module_ids()
    assert isinstance(
        unwrap_match_rules(registry.get_match_rules(MatchRulesKey.TREASURE_HUNT.value)),
        TreasureHuntMatchRules,
    )
    assert isinstance(
        unwrap_match_rules(get_match_rules(MatchRulesKey.TREASURE_HUNT.value)),
        TreasureHuntMatchRules,
    )

    engine = WorldEngine(world_id="1", capacity=20)
    assert engine.tables is not None
    for table_id in TREASURE_HUNT_TABLE_IDS:
        table = engine.tables.get(table_id)
        assert table is not None
        assert table.definition.rules_key == MatchRulesKey.TREASURE_HUNT.value
        assert table.definition.room_ext_id == COVE_EXT_ID
        assert isinstance(unwrap_match_rules(table.rules), TreasureHuntMatchRules)

    assert isinstance(
        unwrap_match_rules(engine.tables.get(1).rules),
        FindFourMatchRules,
    )
    assert isinstance(
        unwrap_match_rules(engine.tables.get(100).rules),
        MancalaMatchRules,
    )
    assert engine.matches is not None
    assert isinstance(unwrap_match_rules(engine.matches.get(1).rules), StubMatchRules)


@pytest.mark.asyncio
async def test_treasure_hunt_via_match_service_settle() -> None:
    engine = WorldEngine(world_id="3", capacity=20, seed_builtin_waddles=False)
    assert engine.matches is not None
    engine.matches.register(
        WaddleDefinition(
            waddle_id=81,
            room_ext_id=100,
            seat_count=2,
            kind=MatchKind.WADDLE,
            arena_ext_id=900,
            rules_key=MatchRulesKey.TREASURE_HUNT.value,
        )
    )
    a = memory_session("a", PlayerRuntime(penguin_id=10, nickname="a"))
    b = memory_session("b", PlayerRuntime(penguin_id=20, nickname="b"))
    await engine.attach_session(a, a.player)  # type: ignore[arg-type]
    await engine.attach_session(b, b.player)  # type: ignore[arg-type]
    await engine.rooms.join(a, 100)
    await engine.rooms.join(b, 100)
    await engine.matches.join_waddle(a, 81)
    await engine.matches.join_waddle(b, 81)

    match = engine.matches.get(81)
    assert match is not None
    match.state["turns_left"] = 1
    match.state["coins_found"] = 3

    final = await engine.matches.apply_move(a, "right|2")
    assert not isinstance(final, MatchError)
    assert final.input.finished is True
    assert final.settled
    # Shared pot: at least the pre-set 3 coins × multiplier ÷ 10.
    assert await engine.economy.balance(10) >= 3
    assert await engine.economy.balance(20) >= 3


def test_requires_two_seats() -> None:
    rules = TreasureHuntMatchRules()
    with pytest.raises(ValueError, match="exactly 2"):
        rules.initial_state(3)
