"""Card-Jitsu Water board MatchRules + Water mat binding."""

from __future__ import annotations

import random

import pytest

from timesio.domain.extensions import build_default_module_registry, unwrap_match_rules
from timesio.domain.match_rules.card_jitsu_water import (
    CARD_JITSU_WATER_ARENA_EXT_ID,
    CARD_JITSU_WATER_WIN_SCORE,
    DOJO_WATER_EXT_ID,
    WATER_MAT_WADDLE_IDS,
    WATER_SENSEI_ROOM_EXT_ID,
    CardJitsuWaterMatchRules,
    parse_card_jitsu_water_move,
    water_column_count,
)
from timesio.domain.world import WorldEngine
from timesio.enums import (
    CardJitsuWaterCellType,
    CardJitsuWaterCommand,
    CardJitsuWaterMoveKind,
    CardJitsuWaterPhase,
    MatchFailureKind,
    MatchRulesKey,
)


def test_water_constants_and_registry() -> None:
    assert WATER_SENSEI_ROOM_EXT_ID == 954
    assert DOJO_WATER_EXT_ID == 816
    assert CARD_JITSU_WATER_ARENA_EXT_ID == 995
    assert WATER_MAT_WADDLE_IDS == (410, 411, 412, 413)
    assert water_column_count(2) == 5
    assert water_column_count(4) == 7

    registry = build_default_module_registry(freeze=True)
    assert registry.has_match_rules(MatchRulesKey.CARD_JITSU_WATER.value)
    rules = unwrap_match_rules(registry.get_match_rules(MatchRulesKey.CARD_JITSU_WATER.value))
    assert isinstance(rules, CardJitsuWaterMatchRules)


def test_parse_water_move_tokens() -> None:
    assert parse_card_jitsu_water_move("103") == (CardJitsuWaterMoveKind.READY, None)
    assert parse_card_jitsu_water_move("ready") == (CardJitsuWaterMoveKind.READY, None)
    assert parse_card_jitsu_water_move("110|3") == (CardJitsuWaterMoveKind.SELECT_CARD, 3)
    assert parse_card_jitsu_water_move("120|21") == (CardJitsuWaterMoveKind.MOVE, 21)
    assert parse_card_jitsu_water_move("121|22") == (CardJitsuWaterMoveKind.THROW, 22)
    assert parse_card_jitsu_water_move("cycle_row") == (CardJitsuWaterMoveKind.CYCLE_ROW, None)
    assert parse_card_jitsu_water_move("") is None
    assert parse_card_jitsu_water_move("110") is None
    assert parse_card_jitsu_water_move("nope") is None


def test_initial_state_shape_and_seat_clamp() -> None:
    rules = CardJitsuWaterMatchRules(rng=random.Random(0))
    state = rules.initial_state(2)
    assert state["columns"] == 5
    assert state["phase"] == CardJitsuWaterPhase.COUNTDOWN.value
    assert len(state["rows"]) == 8  # type: ignore[arg-type]
    assert state["positions"]["0"] == 21  # row 2, col 1
    assert state["positions"]["1"] == 23
    assert len(state["hands"]["0"]) == 5  # type: ignore[index]

    with pytest.raises(ValueError):
        rules.initial_state(1)
    with pytest.raises(ValueError):
        rules.initial_state(5)

    state4 = CardJitsuWaterMatchRules(rng=random.Random(1)).initial_state(4)
    assert state4["columns"] == 7


def test_ready_then_playing_and_select_throw_move() -> None:
    rules = CardJitsuWaterMatchRules(rng=random.Random(2))
    state = rules.initial_state(2)

    # Force an adjacent empty cell in front of seat 0 for a legal move path.
    rows = state["rows"]
    assert isinstance(rows, list)
    front = rows[2]["cells"][1]
    assert isinstance(front, dict)
    front["type"] = int(CardJitsuWaterCellType.EMPTY)
    front["amount"] = 0
    obstacle = rows[2]["cells"][2]
    assert isinstance(obstacle, dict)
    obstacle["type"] = int(CardJitsuWaterCellType.FIRE)
    obstacle["amount"] = 3

    r0 = rules.apply_input(state, seat_index=0, penguin_id=1, move="103")
    assert r0.accepted is True
    assert state["phase"] == CardJitsuWaterPhase.COUNTDOWN.value
    r1 = rules.apply_input(state, seat_index=1, penguin_id=2, move="103")
    assert r1.accepted is True
    assert state["phase"] == CardJitsuWaterPhase.PLAYING.value
    assert any(tok[0] == CardJitsuWaterCommand.PLAYER_INIT.value for tok in r1.broadcasts)

    hand0 = state["hands"]["0"]
    assert isinstance(hand0, list)
    waterish = next(
        (
            card
            for card in hand0
            if isinstance(card, dict) and card.get("element") == "w" and int(card["value"]) >= 3
        ),
        hand0[0],
    )
    assert isinstance(waterish, dict)
    # Ensure selected card beats fire.
    waterish["element"] = "w"
    waterish["value"] = 5
    pick = rules.apply_input(
        state,
        seat_index=0,
        penguin_id=1,
        move=f"110|{waterish['hand_id']}",
    )
    assert pick.accepted is True
    assert pick.private_follow_ups[0][0][0] == CardJitsuWaterCommand.CARD_PICK.value

    throw = rules.apply_input(
        state,
        seat_index=0,
        penguin_id=1,
        move=f"121|{obstacle['uid']}",
    )
    assert throw.accepted is True
    assert throw.broadcasts[0][0] == CardJitsuWaterCommand.PLAYER_THROW.value
    assert int(obstacle["amount"]) == 0
    assert int(obstacle["type"]) == int(CardJitsuWaterCellType.EMPTY)

    move = rules.apply_input(
        state,
        seat_index=0,
        penguin_id=1,
        move=f"120|{front['uid']}",
    )
    assert move.accepted is True
    assert move.broadcasts[0][0] == CardJitsuWaterCommand.PLAYER_MOVE.value
    assert state["positions"]["0"] == front["uid"]


def test_weak_throw_and_wrong_phase_rejected() -> None:
    rules = CardJitsuWaterMatchRules(rng=random.Random(3))
    state = rules.initial_state(2)
    early = rules.apply_input(state, seat_index=0, penguin_id=1, move="120|21")
    assert early.accepted is False
    assert early.reason is MatchFailureKind.WRONG_PHASE

    rules.apply_input(state, seat_index=0, penguin_id=1, move="103")
    rules.apply_input(state, seat_index=1, penguin_id=2, move="103")
    rows = state["rows"]
    assert isinstance(rows, list)
    cell = rows[2]["cells"][1]
    assert isinstance(cell, dict)
    cell["type"] = int(CardJitsuWaterCellType.FIRE)
    cell["amount"] = 4
    hand0 = state["hands"]["0"]
    assert isinstance(hand0, list) and isinstance(hand0[0], dict)
    hand0[0]["element"] = "f"  # same element grows, but snow would lose
    hand0[0]["element"] = "s"  # snow loses to fire
    rules.apply_input(state, seat_index=0, penguin_id=1, move=f"110|{hand0[0]['hand_id']}")
    weak = rules.apply_input(state, seat_index=0, penguin_id=1, move=f"121|{cell['uid']}")
    assert weak.accepted is True
    assert weak.private_follow_ups[0][0][0] == CardJitsuWaterCommand.PLAYER_FAIL.value
    assert int(cell["amount"]) == 4


def test_gong_finish_and_forfeit() -> None:
    rules = CardJitsuWaterMatchRules(rng=random.Random(4))
    state = rules.initial_state(2)
    rules.apply_input(state, seat_index=0, penguin_id=1, move="103")
    rules.apply_input(state, seat_index=1, penguin_id=2, move="103")

    rows = state["rows"]
    assert isinstance(rows, list)
    last_uid = int(rows[-1]["uid"])
    gong_row = last_uid - 2
    # Place seat 0 on an empty cell in the gong row, adjacent from current.
    positions = state["positions"]
    assert isinstance(positions, dict)
    current = int(positions["0"])
    # Teleport setup: clear path by setting position to a cell next to gong target.
    target_uid = gong_row * 10 + 1
    target = None
    for row in rows:
        assert isinstance(row, dict)
        if int(row["uid"]) == gong_row:
            target = row["cells"][1]
            break
    assert isinstance(target, dict)
    target["type"] = int(CardJitsuWaterCellType.EMPTY)
    target["amount"] = 0
    # Put player on adjacent cell in previous row.
    prev = None
    for row in rows:
        assert isinstance(row, dict)
        if int(row["uid"]) == gong_row - 1:
            prev = row["cells"][1]
            break
    assert isinstance(prev, dict)
    old = None
    for row in rows:
        assert isinstance(row, dict)
        for cell in row["cells"]:  # type: ignore[union-attr]
            assert isinstance(cell, dict)
            if int(cell["uid"]) == current:
                old = cell
                break
    assert isinstance(old, dict)
    old["has_player"] = False
    prev["type"] = int(CardJitsuWaterCellType.EMPTY)
    prev["amount"] = 0
    prev["has_player"] = True
    positions["0"] = int(prev["uid"])

    win = rules.apply_input(state, seat_index=0, penguin_id=1, move=f"120|{target_uid}")
    assert win.finished is True
    assert win.scores[0] == CARD_JITSU_WATER_WIN_SCORE
    assert win.broadcasts[0][0] == CardJitsuWaterCommand.PLAYER_MOVE.value
    assert any(tok[0] == CardJitsuWaterCommand.GAME_WON.value for tok in win.broadcasts)

    state2 = CardJitsuWaterMatchRules(rng=random.Random(5)).initial_state(2)
    forfeited = rules.forfeit(state2, seat_index=0, penguin_id=1)
    assert forfeited.accepted is True
    assert forfeited.finished is True
    assert forfeited.scores[0] == 0
    assert forfeited.scores[1] == CARD_JITSU_WATER_WIN_SCORE


def test_cycle_row_eliminates_and_bootstrap_helpers() -> None:
    rules = CardJitsuWaterMatchRules(rng=random.Random(6))
    state = rules.initial_state(2)
    boots = rules.bootstrap_broadcasts(state)
    assert boots[0][0] == CardJitsuWaterCommand.BOARD_INIT.value
    private = rules.bootstrap_unicasts(state)
    assert private[0][0][0] == CardJitsuWaterCommand.PLAYER_INDEX.value
    assert private[0][1][0] == CardJitsuWaterCommand.CARD_INIT.value

    # Fill to max rows then cycle to drop the first row with a player.
    while len(state["rows"]) < 9:  # type: ignore[arg-type]
        rules.apply_input(state, seat_index=0, penguin_id=1, move="cycle_row")
    # Seat 0 starts on row uid 2; after enough drops that row falls.
    # Keep cycling until someone falls or board advances.
    dropped = False
    for _ in range(12):
        result = rules.apply_input(state, seat_index=0, penguin_id=1, move="cycle_row")
        assert result.accepted is True
        if any(
            tok and (
                str(tok[0]).startswith(CardJitsuWaterCommand.PLAYER_KILL.value)
                or str(tok[0]).startswith("pk")
            )
            for tok in result.broadcasts
        ):
            dropped = True
            break
    assert dropped or state.get("finished") is True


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
