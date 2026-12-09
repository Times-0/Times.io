"""Card-Jitsu MatchRules: deal/hand, power cards, color banks, forfeit."""

from __future__ import annotations

from timesio.domain.extensions import build_default_module_registry
from timesio.domain.match import StubMatchRules, WaddleDefinition, get_match_rules
from timesio.domain.match_rules.card_jitsu import (
    CARD_JITSU_BANK_TARGET,
    CARD_JITSU_DRAW_SCORE,
    CARD_JITSU_HAND_SIZE,
    CARD_JITSU_LOSS_SCORE,
    CARD_JITSU_WIN_SCORE,
    CardJitsuMatchRules,
    card_def,
    check_mixed_element_win,
    check_same_element_win,
    dealt_card_wire,
    evaluate_bank_win,
    parse_card_jitsu_move,
    round_winner_seat,
)
from timesio.domain.player import PlayerRuntime
from timesio.domain.session import memory_session
from timesio.domain.world import WorldEngine
from timesio.enums import (
    CardJitsuColor,
    CardJitsuElement,
    CardJitsuMoveKind,
    CardJitsuOutcome,
    CardJitsuPowerId,
    CardJitsuWinPattern,
    MatchFailureKind,
    MatchKind,
    MatchRulesKey,
)
from timesio.errors import MatchError


def test_parse_card_jitsu_move_forms() -> None:
    assert parse_card_jitsu_move("deal") == (
        CardJitsuMoveKind.DEAL,
        None,
        None,
        None,
        None,
    )
    assert parse_card_jitsu_move("pick|3") == (
        CardJitsuMoveKind.PICK,
        3,
        None,
        None,
        None,
    )
    assert parse_card_jitsu_move("pick|f|5|b") == (
        CardJitsuMoveKind.PICK,
        None,
        CardJitsuElement.FIRE,
        5,
        CardJitsuColor.BLUE,
    )
    assert parse_card_jitsu_move("pick,w,2,r") == (
        CardJitsuMoveKind.PICK,
        None,
        CardJitsuElement.WATER,
        2,
        CardJitsuColor.RED,
    )
    assert parse_card_jitsu_move("pick s 9 y") == (
        CardJitsuMoveKind.PICK,
        None,
        CardJitsuElement.SNOW,
        9,
        CardJitsuColor.YELLOW,
    )
    assert parse_card_jitsu_move("") is None
    assert parse_card_jitsu_move("pick|x|2|b") is None
    assert parse_card_jitsu_move("pick|f|99|b") is None
    assert parse_card_jitsu_move("pick|f|1|b") is None
    assert parse_card_jitsu_move("pick|f|5") is None
    assert parse_card_jitsu_move("pick|f|5|z") is None
    assert parse_card_jitsu_move("pick|0") is None
    assert parse_card_jitsu_move("power|1") is None


def test_round_winner_elemental_rps() -> None:
    assert (
        round_winner_seat(
            CardJitsuElement.FIRE,
            2,
            CardJitsuElement.SNOW,
            12,
        )
        == 0
    )
    assert (
        round_winner_seat(
            CardJitsuElement.WATER,
            2,
            CardJitsuElement.FIRE,
            12,
        )
        == 0
    )
    assert (
        round_winner_seat(
            CardJitsuElement.SNOW,
            2,
            CardJitsuElement.WATER,
            12,
        )
        == 0
    )
    assert (
        round_winner_seat(
            CardJitsuElement.FIRE,
            3,
            CardJitsuElement.FIRE,
            5,
        )
        == 1
    )
    assert (
        round_winner_seat(
            CardJitsuElement.FIRE,
            4,
            CardJitsuElement.FIRE,
            4,
        )
        == -1
    )


def test_bank_win_patterns() -> None:
    same = check_same_element_win(
        [
            {"element": "f", "value": 3, "color": "b"},
            {"element": "f", "value": 5, "color": "r"},
            {"element": "f", "value": 2, "color": "y"},
        ]
    )
    assert same is not None
    assert same[0] is CardJitsuWinPattern.SAME_ELEMENT

    assert (
        check_same_element_win(
            [
                {"element": "w", "value": 3, "color": "b"},
                {"element": "w", "value": 5, "color": "b"},
                {"element": "w", "value": 2, "color": "y"},
            ]
        )
        is None
    )

    mixed = check_mixed_element_win(
        [
            {"element": "f", "value": 3, "color": "b"},
            {"element": "w", "value": 4, "color": "r"},
            {"element": "s", "value": 5, "color": "y"},
        ]
    )
    assert mixed is not None
    assert mixed[0] is CardJitsuWinPattern.MIXED_ELEMENTS

    assert (
        check_mixed_element_win(
            [
                {"element": "f", "value": 3, "color": "b"},
                {"element": "w", "value": 4, "color": "b"},
                {"element": "s", "value": 5, "color": "y"},
            ]
        )
        is None
    )

    evaluated = evaluate_bank_win(
        [
            {"element": "s", "value": 2, "color": "o"},
            {"element": "s", "value": 6, "color": "p"},
            {"element": "s", "value": 8, "color": "g"},
        ]
    )
    assert evaluated is not None
    assert evaluated[0] is CardJitsuWinPattern.SAME_ELEMENT


def test_deal_fills_hand_to_five() -> None:
    rules = CardJitsuMatchRules(seed=7)
    state = rules.initial_state(2)
    deal = rules.apply_input(state, seat_index=0, penguin_id=1, move="deal")
    assert deal.accepted is True
    assert state["deal_count"] == 1
    assert len(state["hands"][0]) == CARD_JITSU_HAND_SIZE
    assert deal.move_args[0] == 0
    assert deal.move_args[1] == CardJitsuMoveKind.DEAL.value
    assert len(deal.move_args) == 2 + CARD_JITSU_HAND_SIZE
    for token in deal.move_args[2:]:
        assert isinstance(token, str)
        parts = str(token).split("|")
        assert len(parts) == 6
        instance_id = int(parts[0])
        assert instance_id in state["hands"][0]
        definition = card_def(int(parts[1]))
        assert token == dealt_card_wire(instance_id, definition)

    # Second deal tops up after a pick removes one card.
    instance = next(iter(state["hands"][0]))
    pick = rules.apply_input(state, seat_index=0, penguin_id=1, move=f"pick|{instance}")
    assert pick.accepted is True
    assert len(state["hands"][0]) == CARD_JITSU_HAND_SIZE - 1
    deal2 = rules.apply_input(state, seat_index=0, penguin_id=1, move="deal")
    assert deal2.accepted is True
    assert len(state["hands"][0]) == CARD_JITSU_HAND_SIZE
    assert len(deal2.move_args) == 3  # seat, deal, one card


def test_pick_instance_and_legacy_synthetic() -> None:
    rules = CardJitsuMatchRules(seed=1)
    state = rules.initial_state(2)
    rules.apply_input(state, seat_index=0, penguin_id=1, move="deal")
    instance = next(iter(state["hands"][0]))
    first = rules.apply_input(state, seat_index=0, penguin_id=1, move=f"pick|{instance}")
    assert first.accepted is True
    assert first.move_args == (0, CardJitsuMoveKind.PICK.value, instance)
    assert instance not in state["hands"][0]

    bad = rules.apply_input(state, seat_index=0, penguin_id=1, move=f"pick|{instance}")
    assert bad.accepted is False
    assert bad.reason is MatchFailureKind.INVALID_MOVE

    # Legacy e|v|c still resolves a round for color-bank tests.
    second = rules.apply_input(state, seat_index=1, penguin_id=2, move="pick|s|2|o")
    assert second.accepted is True
    assert second.follow_up_moves
    assert second.follow_up_moves[-1][:2] == (1, CardJitsuMoveKind.JUDGE.value)


def test_illegal_and_double_pick_rejected() -> None:
    rules = CardJitsuMatchRules()
    state = rules.initial_state(2)

    bad = rules.apply_input(state, seat_index=0, penguin_id=1, move="nope")
    assert bad.accepted is False
    assert bad.reason is MatchFailureKind.INVALID_MOVE

    first = rules.apply_input(state, seat_index=0, penguin_id=1, move="pick|f|5|b")
    assert first.accepted is True
    assert first.finished is False

    double = rules.apply_input(state, seat_index=0, penguin_id=1, move="pick|w|2|r")
    assert double.accepted is False
    assert double.reason is MatchFailureKind.INVALID_MOVE


def test_tie_round_awards_no_bank_card() -> None:
    rules = CardJitsuMatchRules()
    state = rules.initial_state(2)
    a = rules.apply_input(state, seat_index=0, penguin_id=1, move="pick|f|4|b")
    b = rules.apply_input(state, seat_index=1, penguin_id=2, move="pick|f|4|r")
    assert a.accepted and b.accepted
    assert state["last_judge"] == -1
    assert state["banks"][0] == []
    assert state["banks"][1] == []
    assert b.follow_up_moves[-1] == (1, CardJitsuMoveKind.JUDGE.value, -1)


def test_same_element_color_bank_wins() -> None:
    rules = CardJitsuMatchRules()
    state = rules.initial_state(2)

    colors = ("b", "r", "y")
    last = None
    for color in colors:
        a = rules.apply_input(state, seat_index=0, penguin_id=1, move=f"pick|f|5|{color}")
        assert a.accepted is True
        last = rules.apply_input(state, seat_index=1, penguin_id=2, move="pick|s|2|o")
        assert last.accepted is True

    assert last is not None
    assert state["finished"] is True
    assert state["outcome"] == CardJitsuOutcome.WIN.value
    assert state["winner_seat"] == 0
    assert state["win_pattern"] == CardJitsuWinPattern.SAME_ELEMENT.value
    assert len(state["banks"][0]) == CARD_JITSU_BANK_TARGET
    assert last.scores[0] == CARD_JITSU_WIN_SCORE
    assert last.scores[1] == CARD_JITSU_LOSS_SCORE
    assert last.follow_up_moves[-1] == (1, CardJitsuMoveKind.JUDGE.value, 0)


def test_mixed_element_color_bank_wins() -> None:
    rules = CardJitsuMatchRules()
    state = rules.initial_state(2)

    rounds = (
        ("f", "b", "s", "o"),
        ("w", "r", "f", "o"),
        ("s", "y", "w", "o"),
    )
    last = None
    for my_el, my_color, opp_el, opp_color in rounds:
        a = rules.apply_input(
            state, seat_index=0, penguin_id=1, move=f"pick|{my_el}|5|{my_color}"
        )
        assert a.accepted is True
        last = rules.apply_input(
            state, seat_index=1, penguin_id=2, move=f"pick|{opp_el}|2|{opp_color}"
        )
        assert last.accepted is True

    assert last is not None
    assert state["finished"] is True
    assert state["winner_seat"] == 0
    assert state["win_pattern"] == CardJitsuWinPattern.MIXED_ELEMENTS.value
    assert last.scores[0] == CARD_JITSU_WIN_SCORE


def test_forfeit_after_deal() -> None:
    rules = CardJitsuMatchRules(seed=3)
    state = rules.initial_state(2)
    deal = rules.apply_input(state, seat_index=0, penguin_id=1, move="deal")
    assert deal.accepted is True
    forfeit = rules.forfeit(state, seat_index=0, penguin_id=1)
    assert forfeit.finished is True
    assert state["winner_seat"] == 1
    assert forfeit.scores[0] == 0
    assert forfeit.scores[1] == CARD_JITSU_WIN_SCORE


def test_simultaneous_bank_completion_is_draw() -> None:
    rules = CardJitsuMatchRules()
    state = rules.initial_state(2)
    state["banks"] = {
        0: [
            {"element": "f", "value": 3, "color": "b"},
            {"element": "f", "value": 4, "color": "r"},
        ],
        1: [
            {"element": "w", "value": 3, "color": "g"},
            {"element": "w", "value": 4, "color": "y"},
            {"element": "w", "value": 5, "color": "o"},
        ],
    }
    a = rules.apply_input(state, seat_index=0, penguin_id=1, move="pick|f|6|y")
    b = rules.apply_input(state, seat_index=1, penguin_id=2, move="pick|s|2|p")
    assert a.accepted and b.accepted
    assert state["finished"] is True
    assert state["outcome"] == CardJitsuOutcome.DRAW.value
    assert state["winner_seat"] is None
    assert b.scores[0] == CARD_JITSU_DRAW_SCORE
    assert b.scores[1] == CARD_JITSU_DRAW_SCORE


def test_power_reverse_values_next_round() -> None:
    """Power 1 (on played): same-element lower value wins next round."""
    rules = CardJitsuMatchRules()
    state = rules.initial_state(2)
    # Seat 0 plays reverse power card and loses to water>fire so power still arms.
    a = rules.apply_input(
        state,
        seat_index=0,
        penguin_id=1,
        move="pick|f|10|y",  # will inject power via state after
    )
    # Inject power_id onto seat 0's chosen before seat 1 answers.
    assert a.accepted
    chosen = state["chosen"][0]
    assert isinstance(chosen, dict)
    chosen["power_id"] = int(CardJitsuPowerId.REVERSE_VALUES)
    b = rules.apply_input(state, seat_index=1, penguin_id=2, move="pick|w|2|b")
    assert b.accepted
    assert int(CardJitsuPowerId.REVERSE_VALUES) in state["powers"]
    assert any(
        move[1] == CardJitsuMoveKind.POWER.value
        and move[3] == int(CardJitsuPowerId.REVERSE_VALUES)
        for move in b.follow_up_moves
    )

    # Next round: both fire; without reverse 8>3 seat0 wins; with reverse seat1 wins.
    c = rules.apply_input(state, seat_index=0, penguin_id=1, move="pick|f|8|r")
    d = rules.apply_input(state, seat_index=1, penguin_id=2, move="pick|f|3|g")
    assert c.accepted and d.accepted
    assert state["last_judge"] == 1
    assert state["banks"][1][-1]["element"] == "f"
    assert state["powers"] == {}


def test_power_own_plus_two_on_scored() -> None:
    rules = CardJitsuMatchRules()
    state = rules.initial_state(2)
    a = rules.apply_input(state, seat_index=0, penguin_id=1, move="pick|f|5|b")
    assert a.accepted
    chosen = state["chosen"][0]
    assert isinstance(chosen, dict)
    chosen["power_id"] = int(CardJitsuPowerId.OWN_PLUS_TWO)
    b = rules.apply_input(state, seat_index=1, penguin_id=2, move="pick|s|2|o")
    assert b.accepted
    assert state["last_judge"] == 0
    assert int(CardJitsuPowerId.OWN_PLUS_TWO) in state["powers"]
    power_move = next(
        m for m in b.follow_up_moves if m[1] == CardJitsuMoveKind.POWER.value
    )
    # Affects own player → sender == recipient == winner.
    assert power_move[0] == 0 and power_move[2] == 0
    assert power_move[3] == int(CardJitsuPowerId.OWN_PLUS_TWO)

    c = rules.apply_input(state, seat_index=0, penguin_id=1, move="pick|f|4|r")
    d = rules.apply_input(state, seat_index=1, penguin_id=2, move="pick|f|5|y")
    assert c.accepted and d.accepted
    # Seat 0's 4 becomes 6 → beats seat 1's 5.
    assert state["last_judge"] == 0


def test_power_discard_element_on_scored() -> None:
    rules = CardJitsuMatchRules()
    state = rules.initial_state(2)
    state["banks"] = {
        0: [],
        1: [
            {"element": "s", "value": 3, "color": "g", "instance_id": 90},
            {"element": "f", "value": 4, "color": "r", "instance_id": 91},
        ],
    }
    a = rules.apply_input(state, seat_index=0, penguin_id=1, move="pick|f|8|r")
    assert a.accepted
    chosen = state["chosen"][0]
    assert isinstance(chosen, dict)
    chosen["power_id"] = int(CardJitsuPowerId.DISCARD_SNOW)
    b = rules.apply_input(state, seat_index=1, penguin_id=2, move="pick|s|2|o")
    assert b.accepted
    assert state["last_judge"] == 0
    assert all(card["element"] != "s" for card in state["banks"][1])
    power_move = next(
        m for m in b.follow_up_moves if m[1] == CardJitsuMoveKind.POWER.value
    )
    assert power_move[3] == int(CardJitsuPowerId.DISCARD_SNOW)
    assert 90 in power_move[4:]


def test_power_element_replace_current_round() -> None:
    rules = CardJitsuMatchRules()
    state = rules.initial_state(2)
    # Seat 0 plays water→fire replace; seat 1 plays water 12.
    # Without replace, seat1 water beats seat0 fire; with replace both fire → values.
    a = rules.apply_input(state, seat_index=0, penguin_id=1, move="pick|f|8|g")
    assert a.accepted
    chosen = state["chosen"][0]
    assert isinstance(chosen, dict)
    chosen["power_id"] = int(CardJitsuPowerId.WATER_TO_FIRE)
    b = rules.apply_input(state, seat_index=1, penguin_id=2, move="pick|w|12|b")
    assert b.accepted
    # Water became fire; seat1's 12 beats seat0's 8.
    assert state["last_judge"] == 1
    assert any(
        m[1] == CardJitsuMoveKind.POWER.value
        and m[3] == int(CardJitsuPowerId.WATER_TO_FIRE)
        for m in b.follow_up_moves
    )


def test_power_block_prevents_element_and_can_forfeit() -> None:
    rules = CardJitsuMatchRules()
    state = rules.initial_state(2)
    # Keep a non-snow card in seat 1's hand so arming BLOCK_SNOW does not
    # immediately end the match (empty/all-blocked hand → instant loss).
    state["hands"] = {
        0: {},
        1: {
            50: {
                "instance_id": 50,
                "catalog_id": 1,
                "element": "f",
                "value": 3,
                "color": "b",
                "power_id": 0,
                "player": 1,
                "opponent": 0,
            }
        },
    }
    a = rules.apply_input(state, seat_index=0, penguin_id=1, move="pick|f|10|b")
    assert a.accepted
    chosen = state["chosen"][0]
    assert isinstance(chosen, dict)
    chosen["power_id"] = int(CardJitsuPowerId.BLOCK_SNOW)
    b = rules.apply_input(state, seat_index=1, penguin_id=2, move="pick|s|2|o")
    assert b.accepted
    assert state["finished"] is False
    assert int(CardJitsuPowerId.BLOCK_SNOW) in state["powers"]

    # Mixed hand: snow pick rejected while a non-snow card remains.
    state["hands"] = {
        0: {},
        1: {
            1: {
                "instance_id": 1,
                "catalog_id": 9,
                "element": "s",
                "value": 3,
                "color": "g",
                "power_id": 0,
                "player": 1,
                "opponent": 0,
            },
            2: {
                "instance_id": 2,
                "catalog_id": 1,
                "element": "f",
                "value": 3,
                "color": "b",
                "power_id": 0,
                "player": 1,
                "opponent": 0,
            },
        },
    }
    rejected = rules.apply_input(state, seat_index=1, penguin_id=2, move="pick|1")
    assert rejected.accepted is False
    assert rejected.reason is MatchFailureKind.INVALID_MOVE

    # Only snow left → no playable cards under BLOCK_SNOW → forfeit.
    del state["hands"][1][2]
    blocked = rules.apply_input(state, seat_index=1, penguin_id=2, move="pick|1")
    assert blocked.accepted is True
    assert blocked.finished is True
    assert state["winner_seat"] == 0


def test_registry_and_dojo_mat_bind() -> None:
    from timesio.domain.extensions import unwrap_match_rules

    registry = build_default_module_registry()
    rules = unwrap_match_rules(registry.get_match_rules(MatchRulesKey.CARD_JITSU.value))
    assert isinstance(rules, CardJitsuMatchRules)
    assert not isinstance(rules, StubMatchRules)
    assert get_match_rules(MatchRulesKey.CARD_JITSU.value)

    engine = WorldEngine(world_id="1", capacity=20)
    assert engine.card_jitsu is not None
    assert engine.tables is not None
    mat = engine.tables.get(310)
    assert mat is not None
    assert mat.definition.rules_key == MatchRulesKey.CARD_JITSU.value
    assert mat.definition.room_ext_id == 320
    assert isinstance(unwrap_match_rules(mat.rules), CardJitsuMatchRules)
    for table_id in (311, 312, 313):
        bound = engine.tables.get(table_id)
        assert bound is not None
        assert bound.definition.rules_key == MatchRulesKey.CARD_JITSU.value
        assert engine.matches is None or engine.matches.get(table_id) is None


async def test_match_service_deal_pick_through_card_rules() -> None:
    from timesio.enums import MatchPhase

    engine = WorldEngine(world_id="1", capacity=20)
    assert engine.matches is not None
    engine.matches.register(
        WaddleDefinition(
            waddle_id=777,
            room_ext_id=100,
            seat_count=2,
            kind=MatchKind.WADDLE,
            arena_ext_id=998,
            rules_key=MatchRulesKey.CARD_JITSU.value,
        )
    )
    s1 = memory_session("a")
    s1.player = PlayerRuntime(penguin_id=1, nickname="a", color=1)
    s2 = memory_session("b")
    s2.player = PlayerRuntime(penguin_id=2, nickname="b", color=2)
    await engine.rooms.join(s1, 100)
    await engine.rooms.join(s2, 100)

    join1 = await engine.matches.join_waddle(s1, 777)
    join2 = await engine.matches.join_waddle(s2, 777)
    assert not isinstance(join1, MatchError)
    assert not isinstance(join2, MatchError)

    match = engine.matches.get(777)
    assert match is not None
    match.phase = MatchPhase.ACTIVE
    # Seeded rules for deterministic deal in this waddle instance.
    match.rules = CardJitsuMatchRules(seed=11)
    match.state = match.rules.initial_state(2)
    engine.matches._by_penguin[1] = 777
    engine.matches._by_penguin[2] = 777
    s1.player.playing = True
    s2.player.playing = True

    deal1 = await engine.matches.apply_move(s1, "deal")
    deal2 = await engine.matches.apply_move(s2, "deal")
    assert not isinstance(deal1, MatchError)
    assert not isinstance(deal2, MatchError)
    assert len(match.state["hands"][0]) == CARD_JITSU_HAND_SIZE
    assert any(
        isinstance(msg, object) and "deal" in getattr(msg, "encode", lambda: "")()
        for msg in deal1.messages
    )

    colors = ("b", "r", "y")
    finished = False
    for color in colors:
        r1 = await engine.matches.apply_move(s1, f"pick|f|5|{color}")
        assert not isinstance(r1, MatchError)
        r2 = await engine.matches.apply_move(s2, "pick|s|2|o")
        assert not isinstance(r2, MatchError)
        # Completing pick should also broadcast judge follow-up.
        assert any("judge" in m.encode() for m in r2.messages)
        if r2.input.finished:
            finished = True
            break

    assert finished or bool(match.state.get("finished"))
    assert match.state.get("win_pattern") == CardJitsuWinPattern.SAME_ELEMENT.value
