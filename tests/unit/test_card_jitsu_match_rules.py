"""Card-Jitsu MatchRules stub: RPS judge / win / forfeit / registry bind."""

from __future__ import annotations

from timesio.domain.extensions import build_default_module_registry
from timesio.domain.match import StubMatchRules, WaddleDefinition, get_match_rules
from timesio.domain.match_rules.card_jitsu import (
    CARD_JITSU_LOSS_SCORE,
    CARD_JITSU_WIN_ROUNDS,
    CARD_JITSU_WIN_SCORE,
    CardJitsuMatchRules,
    parse_card_jitsu_move,
    round_winner_seat,
)
from timesio.domain.player import PlayerRuntime
from timesio.domain.session import memory_session
from timesio.domain.world import WorldEngine
from timesio.enums import (
    CardJitsuElement,
    CardJitsuMoveKind,
    CardJitsuOutcome,
    MatchFailureKind,
    MatchKind,
    MatchRulesKey,
)
from timesio.errors import MatchError


def test_parse_card_jitsu_move_forms() -> None:
    assert parse_card_jitsu_move("deal") == (CardJitsuMoveKind.DEAL, None, None)
    assert parse_card_jitsu_move("pick|f|5") == (
        CardJitsuMoveKind.PICK,
        CardJitsuElement.FIRE,
        5,
    )
    assert parse_card_jitsu_move("pick,w,2") == (
        CardJitsuMoveKind.PICK,
        CardJitsuElement.WATER,
        2,
    )
    assert parse_card_jitsu_move("pick s 9") == (
        CardJitsuMoveKind.PICK,
        CardJitsuElement.SNOW,
        9,
    )
    assert parse_card_jitsu_move("") is None
    assert parse_card_jitsu_move("pick|x|1") is None
    assert parse_card_jitsu_move("pick|f|99") is None


def test_round_winner_elemental_rps() -> None:
    assert (
        round_winner_seat(
            CardJitsuElement.FIRE,
            1,
            CardJitsuElement.SNOW,
            12,
        )
        == 0
    )
    assert (
        round_winner_seat(
            CardJitsuElement.WATER,
            1,
            CardJitsuElement.FIRE,
            12,
        )
        == 0
    )
    assert (
        round_winner_seat(
            CardJitsuElement.SNOW,
            1,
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


def test_illegal_and_double_pick_rejected() -> None:
    rules = CardJitsuMatchRules()
    state = rules.initial_state(2)

    bad = rules.apply_input(state, seat_index=0, penguin_id=1, move="nope")
    assert bad.accepted is False
    assert bad.reason is MatchFailureKind.INVALID_MOVE

    first = rules.apply_input(state, seat_index=0, penguin_id=1, move="pick|f|5")
    assert first.accepted is True
    assert first.finished is False

    double = rules.apply_input(state, seat_index=0, penguin_id=1, move="pick|w|2")
    assert double.accepted is False
    assert double.reason is MatchFailureKind.INVALID_MOVE


def test_simultaneous_pick_judges_and_wins() -> None:
    rules = CardJitsuMatchRules(win_rounds=2)
    state = rules.initial_state(2)

    for _ in range(2):
        a = rules.apply_input(state, seat_index=0, penguin_id=1, move="pick|f|5")
        assert a.accepted is True
        b = rules.apply_input(state, seat_index=1, penguin_id=2, move="pick|s|1")
        assert b.accepted is True

    assert state["finished"] is True
    assert state["outcome"] == CardJitsuOutcome.WIN.value
    assert state["winner_seat"] == 0
    assert state["bank"][0] == 2
    assert b.scores[0] == CARD_JITSU_WIN_SCORE
    assert b.scores[1] == CARD_JITSU_LOSS_SCORE
    assert b.move_args[1] == f"{CardJitsuMoveKind.JUDGE.value}|0"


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


def test_registry_and_dojo_mat_bind() -> None:
    from timesio.domain.extensions import unwrap_match_rules

    registry = build_default_module_registry()
    rules = unwrap_match_rules(registry.get_match_rules(MatchRulesKey.CARD_JITSU.value))
    assert isinstance(rules, CardJitsuMatchRules)
    assert not isinstance(rules, StubMatchRules)
    assert get_match_rules(MatchRulesKey.CARD_JITSU.value)  # fallback path still works

    engine = WorldEngine(world_id="1", capacity=20)
    assert engine.card_jitsu is not None
    assert engine.matches is not None
    mat = engine.matches.get(310)
    assert mat is not None
    assert mat.definition.rules_key == MatchRulesKey.CARD_JITSU.value
    assert mat.definition.room_ext_id == 320
    assert isinstance(unwrap_match_rules(mat.rules), CardJitsuMatchRules)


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
    # Seat both without running arena teleport; exercise rules via apply_move.
    match.phase = MatchPhase.ACTIVE
    match.state = match.rules.initial_state(2)
    engine.matches._by_penguin[1] = 777
    engine.matches._by_penguin[2] = 777
    s1.player.playing = True
    s2.player.playing = True

    finished = False
    for _ in range(CARD_JITSU_WIN_ROUNDS):
        r1 = await engine.matches.apply_move(s1, "pick|f|5")
        assert not isinstance(r1, MatchError)
        r2 = await engine.matches.apply_move(s2, "pick|s|1")
        assert not isinstance(r2, MatchError)
        if r2.input.finished:
            finished = True
            break

    assert finished or bool(match.state.get("finished"))
