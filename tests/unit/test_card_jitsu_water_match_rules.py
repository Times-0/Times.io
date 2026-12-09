"""Card-Jitsu Water MatchRules stub + Water mat binding."""

from __future__ import annotations

from timesio.domain.extensions import build_default_module_registry, unwrap_match_rules
from timesio.domain.match_rules.card_jitsu_water import (
    CARD_JITSU_WATER_ARENA_EXT_ID,
    CARD_JITSU_WATER_WIN_SCORE,
    DOJO_WATER_EXT_ID,
    WATER_MAT_WADDLE_IDS,
    WATER_SENSEI_ROOM_EXT_ID,
    CardJitsuWaterMatchRules,
)
from timesio.domain.world import WorldEngine
from timesio.enums import MatchFailureKind, MatchRulesKey


def test_water_constants_and_registry() -> None:
    assert WATER_SENSEI_ROOM_EXT_ID == 954
    assert DOJO_WATER_EXT_ID == 816
    assert CARD_JITSU_WATER_ARENA_EXT_ID == 995
    assert WATER_MAT_WADDLE_IDS == (410, 411, 412, 413)

    registry = build_default_module_registry(freeze=True)
    assert registry.has_match_rules(MatchRulesKey.CARD_JITSU_WATER.value)
    rules = unwrap_match_rules(registry.get_match_rules(MatchRulesKey.CARD_JITSU_WATER.value))
    assert isinstance(rules, CardJitsuWaterMatchRules)


def test_water_opaque_move_and_forfeit() -> None:
    rules = CardJitsuWaterMatchRules()
    state = rules.initial_state(2)
    accepted = rules.apply_input(state, seat_index=0, penguin_id=1, move="jump|12")
    assert accepted.accepted is True
    assert accepted.finished is False
    assert state["turn"] == 1

    empty = rules.apply_input(state, seat_index=1, penguin_id=2, move="  ")
    assert empty.accepted is False
    assert empty.reason is MatchFailureKind.INVALID_MOVE

    result = rules.forfeit(state, seat_index=0, penguin_id=1)
    assert result.finished is True
    assert result.scores[0] == 0
    assert result.scores[1] == CARD_JITSU_WATER_WIN_SCORE


def test_world_seeds_water_mats_and_rooms() -> None:
    engine = WorldEngine(world_id="1", capacity=50)
    assert engine.rooms.get_by_ext(WATER_SENSEI_ROOM_EXT_ID) is not None
    assert engine.rooms.get_by_ext(DOJO_WATER_EXT_ID) is not None
    assert engine.rooms.get_by_ext(CARD_JITSU_WATER_ARENA_EXT_ID) is not None
    assert engine.matches is not None
    for waddle_id in WATER_MAT_WADDLE_IDS:
        mat = engine.matches.get(waddle_id)
        assert mat is not None
        assert mat.definition.rules_key == MatchRulesKey.CARD_JITSU_WATER.value
        assert mat.definition.room_ext_id == DOJO_WATER_EXT_ID
        assert mat.definition.arena_ext_id == CARD_JITSU_WATER_ARENA_EXT_ID
