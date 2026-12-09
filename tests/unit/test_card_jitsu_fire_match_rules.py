"""Card-Jitsu Fire board MatchRules + Fire mat binding."""

from __future__ import annotations

import pytest

from timesio.domain.extensions import build_default_module_registry, unwrap_match_rules
from timesio.domain.match_rules.card_jitsu_fire import (
    CARD_JITSU_FIRE_ARENA_EXT_ID,
    CARD_JITSU_FIRE_LOSS_SCORE,
    CARD_JITSU_FIRE_SECOND_SCORE,
    CARD_JITSU_FIRE_WIN_SCORE,
    DOJO_FIRE_EXT_ID,
    FIRE_BOARD_SPACES,
    FIRE_BOARD_TILES,
    FIRE_DEFAULT_TILES,
    FIRE_HAND_SIZE,
    FIRE_MAT_WADDLE_IDS,
    FIRE_SENSEI_ROOM_EXT_ID,
    FIRE_START_ENERGY,
    CardJitsuFireMatchRules,
    parse_card_jitsu_fire_move,
)
from timesio.domain.world import WorldEngine
from timesio.enums import (
    CardJitsuElement,
    CardJitsuFireBattleType,
    CardJitsuFireMoveKind,
    CardJitsuFirePhase,
    CardJitsuFireTileSymbol,
    MatchFailureKind,
    MatchRulesKey,
)


def _fixed_spin(amount: int):
    return lambda: amount


def test_fire_constants_and_registry() -> None:
    assert FIRE_SENSEI_ROOM_EXT_ID == 953
    assert DOJO_FIRE_EXT_ID == 812
    assert CARD_JITSU_FIRE_ARENA_EXT_ID == 997
    assert FIRE_MAT_WADDLE_IDS == (400, 401, 402, 403)
    assert FIRE_BOARD_SPACES == 16
    assert len(FIRE_BOARD_TILES) == 16
    assert FIRE_DEFAULT_TILES == (0, 8, 4, 12)
    assert FIRE_START_ENERGY == 6
    assert FIRE_HAND_SIZE == 5

    registry = build_default_module_registry(freeze=True)
    assert registry.has_match_rules(MatchRulesKey.CARD_JITSU_FIRE.value)
    rules = unwrap_match_rules(registry.get_match_rules(MatchRulesKey.CARD_JITSU_FIRE.value))
    assert isinstance(rules, CardJitsuFireMatchRules)


def test_parse_fire_moves() -> None:
    assert parse_card_jitsu_fire_move("is|3") == (CardJitsuFireMoveKind.SPINNER, ("3",))
    assert parse_card_jitsu_fire_move("cb,12") == (CardJitsuFireMoveKind.CHOOSE_BOARD, ("12",))
    assert parse_card_jitsu_fire_move("ct f") == (CardJitsuFireMoveKind.CHOOSE_TRUMP, ("f",))
    assert parse_card_jitsu_fire_move("co|1") == (CardJitsuFireMoveKind.CHOOSE_OPPONENT, ("1",))
    assert parse_card_jitsu_fire_move("cc|2") == (CardJitsuFireMoveKind.CHOOSE_CARD, ("2",))
    assert parse_card_jitsu_fire_move("ir") == (CardJitsuFireMoveKind.READY, ())
    assert parse_card_jitsu_fire_move("") is None
    assert parse_card_jitsu_fire_move("nope") is None
    assert parse_card_jitsu_fire_move("is") is None


@pytest.mark.parametrize("seats", [2, 3, 4])
def test_initial_state_board(seats: int) -> None:
    rules = CardJitsuFireMatchRules(spin_chooser=_fixed_spin(3))
    state = rules.initial_state(seats)
    assert state["seat_count"] == seats
    assert state["phase"] == CardJitsuFirePhase.SPIN.value
    assert state["energies"] == {i: FIRE_START_ENERGY for i in range(seats)}
    assert state["positions"] == {i: FIRE_DEFAULT_TILES[i] for i in range(seats)}
    assert state["spin_amount"] == 3
    assert len(state["decks"][0]) == FIRE_HAND_SIZE
    wire = rules.wire_state_for_seat(state, 0)
    assert wire[0] == 0
    assert str(FIRE_START_ENERGY) in str(wire[1])
    assert wire[-1]  # deck csv


def test_initial_state_rejects_bad_seat_counts() -> None:
    rules = CardJitsuFireMatchRules()
    with pytest.raises(ValueError):
        rules.initial_state(1)
    with pytest.raises(ValueError):
        rules.initial_state(5)


def test_spinner_then_land_element_trump_battle() -> None:
    """Seat 0 at tile 0; spin 3 → cw=3 (fire) / ccw=13 (water)."""
    rules = CardJitsuFireMatchRules(spin_chooser=_fixed_spin(3))
    state = rules.initial_state(2)
    assert state["move_cw"] == 3
    assert FIRE_BOARD_TILES[3] is CardJitsuFireTileSymbol.FIRE

    bad_seat = rules.apply_input(state, seat_index=1, penguin_id=2, move="is|1")
    assert bad_seat.accepted is False
    assert bad_seat.reason is MatchFailureKind.NOT_YOUR_TURN

    spun = rules.apply_input(state, seat_index=0, penguin_id=1, move="is|2")
    assert spun.accepted is True
    assert state["phase"] == CardJitsuFirePhase.LAND.value
    assert spun.broadcasts[0][0] == "is"

    illegal = rules.apply_input(state, seat_index=0, penguin_id=1, move="cb|1")
    assert illegal.accepted is False

    land = rules.apply_input(state, seat_index=0, penguin_id=1, move="cb|3")
    assert land.accepted is True
    assert state["phase"] == CardJitsuFirePhase.BATTLE.value
    assert state["battle_type"] == CardJitsuFireBattleType.TRUMP.value
    assert state["battle_element"] == CardJitsuElement.FIRE.value
    assert state["battlers"] == [0, 1]
    assert any(event[0] == "ub" for event in land.broadcasts)
    assert any(event[0] == "sb" for event in land.broadcasts)


def test_cycle_tile_choose_trump() -> None:
    """Spin 4 from tile 0 → cw=4 (cycle)."""
    rules = CardJitsuFireMatchRules(spin_chooser=_fixed_spin(4))
    state = rules.initial_state(2)
    assert state["move_cw"] == 4
    rules.apply_input(state, seat_index=0, penguin_id=1, move="is|0")
    land = rules.apply_input(state, seat_index=0, penguin_id=1, move="cb|4")
    assert land.accepted is True
    assert state["phase"] == CardJitsuFirePhase.CHOOSE_TRUMP.value
    assert any(event[0] == "ct" for event in land.broadcasts)

    trump = rules.apply_input(state, seat_index=0, penguin_id=1, move="ct|w")
    assert trump.accepted is True
    assert state["battle_element"] == CardJitsuElement.WATER.value
    assert state["phase"] == CardJitsuFirePhase.BATTLE.value


def test_battle_tile_duel_two_player() -> None:
    """Force land targets onto battle tile 8 (spin range is only 1–6)."""
    rules = CardJitsuFireMatchRules(spin_chooser=_fixed_spin(1))
    state = rules.initial_state(2)
    state["move_cw"] = 8
    state["move_ccw"] = 8
    assert FIRE_BOARD_TILES[8] is CardJitsuFireTileSymbol.BATTLE
    rules.apply_input(state, seat_index=0, penguin_id=1, move="is|1")
    land = rules.apply_input(state, seat_index=0, penguin_id=1, move="cb|8")
    assert land.accepted is True
    assert state["battle_type"] == CardJitsuFireBattleType.DUEL.value
    assert state["phase"] == CardJitsuFirePhase.BATTLE.value
    assert state["battlers"] == [0, 1]


def test_occupied_tile_forces_duel() -> None:
    """Move seat 0 onto seat 1's starting tile 8 (forced spin targets)."""
    rules = CardJitsuFireMatchRules(spin_chooser=_fixed_spin(1))
    state = rules.initial_state(2)
    state["move_cw"] = 8
    state["move_ccw"] = 8
    rules.apply_input(state, seat_index=0, penguin_id=1, move="is|1")
    land = rules.apply_input(state, seat_index=0, penguin_id=1, move="cb|8")
    assert land.accepted is True
    assert state["battle_type"] == CardJitsuFireBattleType.DUEL.value
    assert set(state["battlers"]) == {0, 1}


def test_trump_resolve_losers_lose_energy() -> None:
    rules = CardJitsuFireMatchRules(spin_chooser=_fixed_spin(3))
    state = rules.initial_state(2)
    # Force known decks: seat0 fire-11, seat1 fire-2.
    state["decks"] = {
        0: [
            {"id": 1, "element": "f", "value": 11},
            {"id": 2, "element": "w", "value": 2},
            {"id": 3, "element": "s", "value": 2},
            {"id": 4, "element": "w", "value": 3},
            {"id": 5, "element": "s", "value": 4},
        ],
        1: [
            {"id": 6, "element": "f", "value": 2},
            {"id": 7, "element": "w", "value": 8},
            {"id": 8, "element": "s", "value": 8},
            {"id": 9, "element": "w", "value": 3},
            {"id": 10, "element": "s", "value": 4},
        ],
    }
    rules.apply_input(state, seat_index=0, penguin_id=1, move="is|1")
    rules.apply_input(state, seat_index=0, penguin_id=1, move="cb|3")
    assert state["phase"] == CardJitsuFirePhase.BATTLE.value

    first = rules.apply_input(state, seat_index=0, penguin_id=1, move="cc|0")
    assert first.accepted is True
    assert first.finished is False

    resolve = rules.apply_input(state, seat_index=1, penguin_id=2, move="cc|0")
    assert resolve.accepted is True
    assert any(event[0] == "rb" for event in resolve.broadcasts)
    assert state["energies"][0] == FIRE_START_ENERGY
    assert state["energies"][1] == FIRE_START_ENERGY - 1
    assert state["phase"] == CardJitsuFirePhase.READY.value


def test_duel_resolve_winner_gains_energy() -> None:
    rules = CardJitsuFireMatchRules(spin_chooser=_fixed_spin(1))
    state = rules.initial_state(2)
    state["move_cw"] = 8
    state["move_ccw"] = 8
    state["decks"] = {
        0: [{"id": i, "element": "f", "value": 9} for i in range(5)],
        1: [{"id": i + 10, "element": "s", "value": 9} for i in range(5)],
    }
    rules.apply_input(state, seat_index=0, penguin_id=1, move="is|0")
    land = rules.apply_input(state, seat_index=0, penguin_id=1, move="cb|8")
    assert land.accepted is True
    assert state["phase"] == CardJitsuFirePhase.BATTLE.value
    rules.apply_input(state, seat_index=0, penguin_id=1, move="cc|0")
    resolve = rules.apply_input(state, seat_index=1, penguin_id=2, move="cc|0")
    assert resolve.accepted is True
    # Fire beats snow → seat 0 wins duel: +1 / −1.
    assert state["energies"][0] == FIRE_START_ENERGY + 1
    assert state["energies"][1] == FIRE_START_ENERGY - 1


def test_ready_advances_turn_and_nt() -> None:
    rules = CardJitsuFireMatchRules(spin_chooser=_fixed_spin(3))
    state = rules.initial_state(2)
    state["phase"] = CardJitsuFirePhase.READY.value
    state["ready"] = {0: False, 1: False}
    first = rules.apply_input(state, seat_index=0, penguin_id=1, move="ir")
    assert first.accepted is True
    assert state["phase"] == CardJitsuFirePhase.READY.value
    second = rules.apply_input(state, seat_index=1, penguin_id=2, move="ir")
    assert second.accepted is True
    assert state["phase"] == CardJitsuFirePhase.SPIN.value
    assert state["turn_seat"] == 1
    assert any(event[0] == "nt" for event in second.broadcasts)


def test_elimination_and_finish_scores() -> None:
    rules = CardJitsuFireMatchRules(spin_chooser=_fixed_spin(3))
    state = rules.initial_state(2)
    state["energies"] = {0: 1, 1: 1}
    state["decks"] = {
        0: [{"id": 1, "element": "f", "value": 11}] + [
            {"id": i, "element": "w", "value": 1} for i in range(2, 6)
        ],
        1: [{"id": 10, "element": "f", "value": 1}] + [
            {"id": i, "element": "w", "value": 1} for i in range(11, 15)
        ],
    }
    rules.apply_input(state, seat_index=0, penguin_id=1, move="is|1")
    rules.apply_input(state, seat_index=0, penguin_id=1, move="cb|3")
    rules.apply_input(state, seat_index=0, penguin_id=1, move="cc|0")
    result = rules.apply_input(state, seat_index=1, penguin_id=2, move="cc|0")
    assert result.finished is True
    assert state["podium"][1] == 2
    assert state["podium"][0] == 1
    assert result.scores[0] == CARD_JITSU_FIRE_WIN_SCORE
    assert result.scores[1] == CARD_JITSU_FIRE_SECOND_SCORE
    assert any(event[0] == "zo" for event in result.broadcasts)


def test_forfeit_finishes_two_player() -> None:
    rules = CardJitsuFireMatchRules(spin_chooser=_fixed_spin(1))
    state = rules.initial_state(2)
    result = rules.forfeit(state, seat_index=0, penguin_id=1)
    assert result.finished is True
    assert result.scores[0] == CARD_JITSU_FIRE_LOSS_SCORE
    assert result.scores[1] == CARD_JITSU_FIRE_WIN_SCORE
    assert result.broadcasts[0][0] == "cz"


def test_forfeit_continues_three_player() -> None:
    rules = CardJitsuFireMatchRules(spin_chooser=_fixed_spin(1))
    state = rules.initial_state(3)
    result = rules.forfeit(state, seat_index=0, penguin_id=1)
    assert result.finished is False
    assert state["energies"][0] == 0
    assert state["podium"][0] == 3
    assert state["energies"][1] == FIRE_START_ENERGY


def test_wrong_phase_and_finished_rejects() -> None:
    rules = CardJitsuFireMatchRules(spin_chooser=_fixed_spin(1))
    state = rules.initial_state(2)
    state["finished"] = True
    state["phase"] = CardJitsuFirePhase.FINISHED.value
    rejected = rules.apply_input(state, seat_index=0, penguin_id=1, move="is|1")
    assert rejected.accepted is False
    assert rejected.reason is MatchFailureKind.WRONG_PHASE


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
