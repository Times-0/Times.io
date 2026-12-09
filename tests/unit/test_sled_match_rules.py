"""Sled Racing MatchRules stub: pos / finish / forfeit + Ski Hill binding."""

from __future__ import annotations

import pytest

from timesio.domain.extensions import build_default_module_registry, unwrap_match_rules
from timesio.domain.match import StubMatchRules, WaddleDefinition, get_match_rules
from timesio.domain.match_rules.sled import (
    SKI_HILL_EXT_ID,
    SLED_ARENA_EXT_ID,
    SLED_PAYOUT_SCORES,
    SLED_TRACK_DEFS,
    SledMatchRules,
    parse_sled_move,
)
from timesio.domain.player import PlayerRuntime
from timesio.domain.session import memory_session
from timesio.domain.world import WorldEngine
from timesio.enums import MatchFailureKind, MatchKind, MatchRulesKey, SledMoveKind
from timesio.errors import MatchError


def test_parse_sled_move() -> None:
    assert parse_sled_move("finish") == (SledMoveKind.FINISH, None)
    assert parse_sled_move("pos|1.5|2|3") == (SledMoveKind.POS, (1.5, 2.0, 3.0))
    assert parse_sled_move("pos,0,1,2") == (SledMoveKind.POS, (0.0, 1.0, 2.0))
    assert parse_sled_move("1.5|2|3") == (SledMoveKind.POS, (1.5, 2.0, 3.0))
    assert parse_sled_move("0|1.5|2|3") == (SledMoveKind.POS, (1.5, 2.0, 3.0))
    assert parse_sled_move("") is None
    assert parse_sled_move("pos|1|2") is None
    assert parse_sled_move("nope") is None


def test_illegal_moves_rejected() -> None:
    rules = SledMatchRules()
    state = rules.initial_state(2)

    bad = rules.apply_input(state, seat_index=0, penguin_id=1, move="x")
    assert bad.accepted is False
    assert bad.reason is MatchFailureKind.INVALID_MOVE

    bad_seat = rules.apply_input(state, seat_index=9, penguin_id=1, move="finish")
    assert bad_seat.accepted is False
    assert bad_seat.reason is MatchFailureKind.INVALID_MOVE


def test_position_update_does_not_finish() -> None:
    rules = SledMatchRules()
    state = rules.initial_state(2)
    result = rules.apply_input(state, seat_index=0, penguin_id=1, move="pos|10|20|1.5")
    assert result.accepted is True
    assert result.finished is False
    assert state["positions"][0] == (10.0, 20.0, 1.5)
    assert result.move_args == (0, 10.0, 20.0, 1.5)


def test_finish_order_payouts() -> None:
    rules = SledMatchRules()
    state = rules.initial_state(2)

    first = rules.apply_input(state, seat_index=1, penguin_id=2, move="finish")
    assert first.accepted is True
    assert first.finished is False
    assert state["scores"][1] == SLED_PAYOUT_SCORES[0]
    assert state["finished_order"] == [1]

    duplicate = rules.apply_input(state, seat_index=1, penguin_id=2, move="finish")
    assert duplicate.accepted is False

    second = rules.apply_input(state, seat_index=0, penguin_id=1, move="finish")
    assert second.accepted is True
    assert second.finished is True
    assert state["scores"][0] == SLED_PAYOUT_SCORES[1]
    assert state["outcome"] == "finished"


def test_forfeit_zeros_seat() -> None:
    rules = SledMatchRules()
    state = rules.initial_state(2)
    rules.apply_input(state, seat_index=0, penguin_id=1, move="finish")
    result = rules.forfeit(state, seat_index=1, penguin_id=2)
    assert result.finished is True
    assert result.scores[1] == 0
    assert result.scores[0] == SLED_PAYOUT_SCORES[0]


def test_registry_and_ski_hill_bind() -> None:
    registry = build_default_module_registry(freeze=True)
    assert registry.has_match_rules(MatchRulesKey.SLED.value)
    assert registry.has_match_rules(MatchRulesKey.STUB.value)
    assert "timesio.match.rules.sled" in registry.module_ids()
    assert isinstance(
        unwrap_match_rules(registry.get_match_rules(MatchRulesKey.SLED.value)),
        SledMatchRules,
    )
    assert isinstance(
        unwrap_match_rules(get_match_rules(MatchRulesKey.SLED.value)),
        SledMatchRules,
    )

    engine = WorldEngine(world_id="1", capacity=20)
    assert engine.matches is not None
    for waddle_id, seat_count in SLED_TRACK_DEFS:
        match = engine.matches.get(waddle_id)
        assert match is not None
        assert match.definition.rules_key == MatchRulesKey.SLED.value
        assert match.definition.room_ext_id == SKI_HILL_EXT_ID
        assert match.definition.arena_ext_id == SLED_ARENA_EXT_ID
        assert match.definition.seat_count == seat_count
        assert isinstance(unwrap_match_rules(match.rules), SledMatchRules)

    stub = engine.matches.get(1)
    assert stub is not None
    assert stub.definition.rules_key == MatchRulesKey.STUB.value
    assert isinstance(unwrap_match_rules(stub.rules), StubMatchRules)


@pytest.mark.asyncio
async def test_sled_via_match_service_settle() -> None:
    engine = WorldEngine(world_id="2", capacity=20, seed_builtin_waddles=False)
    assert engine.matches is not None
    engine.matches.register(
        WaddleDefinition(
            waddle_id=71,
            room_ext_id=100,
            seat_count=2,
            kind=MatchKind.WADDLE,
            arena_ext_id=900,
            rules_key=MatchRulesKey.SLED.value,
        )
    )
    a = memory_session("a", PlayerRuntime(penguin_id=10, nickname="a"))
    b = memory_session("b", PlayerRuntime(penguin_id=20, nickname="b"))
    await engine.attach_session(a, a.player)  # type: ignore[arg-type]
    await engine.attach_session(b, b.player)  # type: ignore[arg-type]
    await engine.rooms.join(a, 100)
    await engine.rooms.join(b, 100)
    await engine.matches.join_waddle(a, 71)
    await engine.matches.join_waddle(b, 71)
    # Sled stays READY after ``sw`` until arena ``z#jz`` from every seat.
    ready_a = await engine.matches.join_match_game(a)
    assert not isinstance(ready_a, MatchError)
    ready_b = await engine.matches.join_match_game(b)
    assert not isinstance(ready_b, MatchError)
    assert ready_b.started is True

    first = await engine.matches.apply_move(a, "finish")
    assert not isinstance(first, MatchError)
    assert first.input.finished is False

    final = await engine.matches.apply_move(b, "finish")
    assert not isinstance(final, MatchError)
    assert final.input.finished is True
    assert final.settled
    # Scores 200 / 100 → MatchSettler ÷10 → 20 / 10 coins (Houdini payout shape).
    assert await engine.economy.balance(10) == 20
    assert await engine.economy.balance(20) == 10


def test_requires_valid_seat_count() -> None:
    rules = SledMatchRules()
    with pytest.raises(ValueError, match="2–4"):
        rules.initial_state(1)
