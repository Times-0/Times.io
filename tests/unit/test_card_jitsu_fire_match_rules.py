"""Card-Jitsu Fire MatchRules stub + Fire mat binding."""

from __future__ import annotations

from timesio.domain.extensions import build_default_module_registry, unwrap_match_rules
from timesio.domain.match_rules.card_jitsu_fire import (
    CARD_JITSU_FIRE_ARENA_EXT_ID,
    CARD_JITSU_FIRE_WIN_SCORE,
    DOJO_FIRE_EXT_ID,
    FIRE_MAT_WADDLE_IDS,
    FIRE_SENSEI_ROOM_EXT_ID,
    CardJitsuFireMatchRules,
)
from timesio.domain.world import WorldEngine
from timesio.enums import MatchFailureKind, MatchRulesKey


def test_fire_constants_and_registry() -> None:
    assert FIRE_SENSEI_ROOM_EXT_ID == 953
    assert DOJO_FIRE_EXT_ID == 812
    assert CARD_JITSU_FIRE_ARENA_EXT_ID == 997
    assert FIRE_MAT_WADDLE_IDS == (400, 401, 402, 403)

    registry = build_default_module_registry(freeze=True)
    assert registry.has_match_rules(MatchRulesKey.CARD_JITSU_FIRE.value)
    rules = unwrap_match_rules(registry.get_match_rules(MatchRulesKey.CARD_JITSU_FIRE.value))
    assert isinstance(rules, CardJitsuFireMatchRules)


def test_fire_opaque_move_and_forfeit() -> None:
    rules = CardJitsuFireMatchRules()
    state = rules.initial_state(2)
    accepted = rules.apply_input(state, seat_index=0, penguin_id=1, move="spin|1")
    assert accepted.accepted is True
    assert accepted.finished is False
    assert state["turn"] == 1

    empty = rules.apply_input(state, seat_index=1, penguin_id=2, move="  ")
    assert empty.accepted is False
    assert empty.reason is MatchFailureKind.INVALID_MOVE

    result = rules.forfeit(state, seat_index=0, penguin_id=1)
    assert result.finished is True
    assert result.scores[0] == 0
    assert result.scores[1] == CARD_JITSU_FIRE_WIN_SCORE


def test_world_seeds_fire_mats_and_rooms() -> None:
    engine = WorldEngine(world_id="1", capacity=50)
    assert engine.rooms.get_by_ext(FIRE_SENSEI_ROOM_EXT_ID) is not None
    assert engine.rooms.get_by_ext(DOJO_FIRE_EXT_ID) is not None
    assert engine.rooms.get_by_ext(CARD_JITSU_FIRE_ARENA_EXT_ID) is not None
    assert engine.matches is not None
    for waddle_id in FIRE_MAT_WADDLE_IDS:
        mat = engine.matches.get(waddle_id)
        assert mat is not None
        assert mat.definition.rules_key == MatchRulesKey.CARD_JITSU_FIRE.value
        assert mat.definition.room_ext_id == DOJO_FIRE_EXT_ID
        assert mat.definition.arena_ext_id == CARD_JITSU_FIRE_ARENA_EXT_ID
