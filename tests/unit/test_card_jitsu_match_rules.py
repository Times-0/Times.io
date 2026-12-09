"""Card-Jitsu MatchRules: RPS judge / color banks / win / draw / forfeit / bind."""

from __future__ import annotations

from timesio.domain.extensions import build_default_module_registry
from timesio.domain.match import StubMatchRules, WaddleDefinition, get_match_rules
from timesio.domain.match_rules.card_jitsu import (
    CARD_JITSU_BANK_TARGET,
    CARD_JITSU_DRAW_SCORE,
    CARD_JITSU_LOSS_SCORE,
    CARD_JITSU_WIN_SCORE,
    CardJitsuMatchRules,
    check_mixed_element_win,
    check_same_element_win,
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
    CardJitsuWinPattern,
    MatchFailureKind,
    MatchKind,
    MatchRulesKey,
)
from timesio.errors import MatchError


def test_parse_card_jitsu_move_forms() -> None:
    assert parse_card_jitsu_move("deal") == (CardJitsuMoveKind.DEAL, None, None, None)
    assert parse_card_jitsu_move("pick|f|5|b") == (
        CardJitsuMoveKind.PICK,
        CardJitsuElement.FIRE,
        5,
        CardJitsuColor.BLUE,
    )
    assert parse_card_jitsu_move("pick,w,2,r") == (
        CardJitsuMoveKind.PICK,
        CardJitsuElement.WATER,
        2,
        CardJitsuColor.RED,
    )
    assert parse_card_jitsu_move("pick s 9 y") == (
        CardJitsuMoveKind.PICK,
        CardJitsuElement.SNOW,
        9,
        CardJitsuColor.YELLOW,
    )
    assert parse_card_jitsu_move("") is None
    assert parse_card_jitsu_move("pick|x|2|b") is None
    assert parse_card_jitsu_move("pick|f|99|b") is None
    assert parse_card_jitsu_move("pick|f|1|b") is None  # crumbs / wiki: values 2–12
    assert parse_card_jitsu_move("pick|f|5") is None  # color required
    assert parse_card_jitsu_move("pick|f|5|z") is None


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

    # Same color blocks same-element completion.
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

    # Duplicate color across elements blocks mix.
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
    assert b.move_args[1] == f"{CardJitsuMoveKind.JUDGE.value}|-1"


def test_same_element_color_bank_wins() -> None:
    rules = CardJitsuMatchRules()
    state = rules.initial_state(2)

    # Seat 0 wins three fire rounds with distinct colors.
    colors = ("b", "r", "y")
    for color in colors:
        a = rules.apply_input(state, seat_index=0, penguin_id=1, move=f"pick|f|5|{color}")
        assert a.accepted is True
        b = rules.apply_input(state, seat_index=1, penguin_id=2, move="pick|s|2|o")
        assert b.accepted is True

    assert state["finished"] is True
    assert state["outcome"] == CardJitsuOutcome.WIN.value
    assert state["winner_seat"] == 0
    assert state["win_pattern"] == CardJitsuWinPattern.SAME_ELEMENT.value
    assert len(state["banks"][0]) == CARD_JITSU_BANK_TARGET
    assert b.scores[0] == CARD_JITSU_WIN_SCORE
    assert b.scores[1] == CARD_JITSU_LOSS_SCORE
    assert b.move_args[1] == f"{CardJitsuMoveKind.JUDGE.value}|0"


def test_mixed_element_color_bank_wins() -> None:
    rules = CardJitsuMatchRules()
    state = rules.initial_state(2)

    rounds = (
        ("f", "b", "s", "o"),  # fire beats snow
        ("w", "r", "f", "o"),  # water beats fire
        ("s", "y", "w", "o"),  # snow beats water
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


def test_deal_stub_and_forfeit() -> None:
    rules = CardJitsuMatchRules()
    state = rules.initial_state(2)
    deal = rules.apply_input(state, seat_index=0, penguin_id=1, move="deal")
    assert deal.accepted is True
    assert state["deal_count"] == 1

    forfeit = rules.forfeit(state, seat_index=0, penguin_id=1)
    assert forfeit.finished is True
    assert state["winner_seat"] == 1
    assert forfeit.scores[0] == 0
    assert forfeit.scores[1] == CARD_JITSU_WIN_SCORE


def test_simultaneous_bank_completion_is_draw() -> None:
    """Both seats already one card from winning → force dual bank via state."""
    rules = CardJitsuMatchRules()
    state = rules.initial_state(2)
    # Prefill near-complete same-element banks; next fire win for seat 0 and
    # water win for seat 1 cannot both happen in one round in live play, so
    # inject seat-1's completing card after seat-0's judge path by seeding.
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
    # Seat 1 already complete; seat 0 completes on this round → both win → draw.
    a = rules.apply_input(state, seat_index=0, penguin_id=1, move="pick|f|6|y")
    b = rules.apply_input(state, seat_index=1, penguin_id=2, move="pick|s|2|p")
    assert a.accepted and b.accepted
    assert state["finished"] is True
    assert state["outcome"] == CardJitsuOutcome.DRAW.value
    assert state["winner_seat"] is None
    assert b.scores[0] == CARD_JITSU_DRAW_SCORE
    assert b.scores[1] == CARD_JITSU_DRAW_SCORE


def test_registry_and_dojo_mat_bind() -> None:
    from timesio.domain.extensions import unwrap_match_rules

    registry = build_default_module_registry()
    rules = unwrap_match_rules(registry.get_match_rules(MatchRulesKey.CARD_JITSU.value))
    assert isinstance(rules, CardJitsuMatchRules)
    assert not isinstance(rules, StubMatchRules)
    assert get_match_rules(MatchRulesKey.CARD_JITSU.value)  # fallback path still works

    engine = WorldEngine(world_id="1", capacity=20)
    assert engine.card_jitsu is not None
    assert engine.tables is not None
    # Dojo mats 310–313 are TableService seats (Find Four / Mancala loop shape).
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


async def test_match_service_apply_pick_through_card_rules() -> None:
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
    match.state = match.rules.initial_state(2)
    engine.matches._by_penguin[1] = 777
    engine.matches._by_penguin[2] = 777
    s1.player.playing = True
    s2.player.playing = True

    colors = ("b", "r", "y")
    finished = False
    for color in colors:
        r1 = await engine.matches.apply_move(s1, f"pick|f|5|{color}")
        assert not isinstance(r1, MatchError)
        r2 = await engine.matches.apply_move(s2, "pick|s|2|o")
        assert not isinstance(r2, MatchError)
        if r2.input.finished:
            finished = True
            break

    assert finished or bool(match.state.get("finished"))
    assert match.state.get("win_pattern") == CardJitsuWinPattern.SAME_ELEMENT.value
