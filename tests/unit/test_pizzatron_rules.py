"""Pizzatron 3000 score / rules / stamps surface — domain + AS2/AS3 XT."""

from __future__ import annotations

import pytest

from timesio.domain.games.pizzatron import (
    PIZZATRON,
    PIZZATRON_MAX_CORRECT,
    PIZZATRON_PERFECT_CANDY_COINS,
    PIZZATRON_PERFECT_NORMAL_COINS,
    PIZZATRON_ROOM_EXT_ID,
    PIZZATRON_RULES,
    PIZZATRON_STAMP_GROUP_ID,
    PIZZATRON_STAMP_IDS,
    PizzatronPizzaResult,
    PizzatronRules,
    PizzatronRunSummary,
)
from timesio.domain.player import PlayerRuntime
from timesio.domain.session import memory_session
from timesio.domain.stamp import MemoryStampStore, StampCatalogEntry, StampService
from timesio.domain.world import WorldEngine
from timesio.enums import (
    Capability,
    ConnectionPhase,
    JoinAction,
    MatchFailureKind,
    PizzatronMode,
    PizzatronOrderKind,
    PizzatronStampKind,
    SoloGameRulesKey,
    WaddleAction,
    XtCategory,
)
from timesio.errors import MatchError
from timesio.protocol.codec import decode_packet
from timesio.protocol.handlers import build_world_router
from timesio.protocol.packets import DualXtPacket, GameOverPacket
from timesio.protocol.router import HandlerDeps


def _player(pid: int, **kwargs: object) -> PlayerRuntime:
    kwargs.setdefault("nickname", f"p{pid}")
    return PlayerRuntime(penguin_id=pid, **kwargs)  # type: ignore[arg-type]


def test_definition_binds_rules_key_divide_and_timeline_stamps() -> None:
    assert PIZZATRON.room_ext_id == PIZZATRON_ROOM_EXT_ID
    assert PIZZATRON.rules_key == SoloGameRulesKey.PIZZATRON.value
    assert PIZZATRON.score_mode.value == "divide_by_ten"
    assert PIZZATRON.stamp_ids == PIZZATRON_STAMP_IDS
    assert len(PIZZATRON.stamp_ids) == 10
    assert PIZZATRON_RULES.stamp_group_id == PIZZATRON_STAMP_GROUP_ID
    assert PIZZATRON_RULES.coins_per_correct(PizzatronMode.NORMAL) == 5
    assert PIZZATRON_RULES.coins_per_correct(PizzatronMode.CANDY) == 10


def test_tip_schedule_and_perfect_run_ceilings() -> None:
    rules = PIZZATRON_RULES
    assert rules.tip_for_streak_position(4) == 0
    assert rules.tip_for_streak_position(5) == 10
    assert rules.tip_for_streak_position(10) == 15
    assert rules.tip_for_streak_position(30) == 35
    assert rules.tip_for_streak_position(40) == 35

    perfect = PizzatronRunSummary(
        mode=PizzatronMode.NORMAL,
        correct_count=PIZZATRON_MAX_CORRECT,
        mistake_count=0,
    )
    assert rules.wiki_coins_for_run(perfect) == PIZZATRON_PERFECT_NORMAL_COINS
    assert rules.client_score_for_run(perfect) == PIZZATRON_PERFECT_NORMAL_COINS * 10
    assert rules.coins_for_score(PIZZATRON_PERFECT_NORMAL_COINS * 10) == (
        PIZZATRON_PERFECT_NORMAL_COINS
    )

    candy = PizzatronRunSummary(
        mode=PizzatronMode.CANDY,
        correct_count=PIZZATRON_MAX_CORRECT,
        mistake_count=0,
    )
    assert rules.wiki_coins_for_run(candy) == PIZZATRON_PERFECT_CANDY_COINS


def test_tip_resets_after_mistake_in_sequence() -> None:
    # 4 correct (no tip) → mistake → 5 correct (tips on 5th of new streak only).
    pizzas = tuple(
        [PizzatronPizzaResult(correct=True)] * 4
        + [PizzatronPizzaResult(correct=False)]
        + [PizzatronPizzaResult(correct=True)] * 5
    )
    run = PizzatronRunSummary(pizzas=pizzas)
    # Base 9×5=45; tip only on streak position 5 of second streak = 10 → 55.
    assert PIZZATRON_RULES.wiki_coins_for_run(run) == 55


def test_stamp_kinds_specialty_and_flawless() -> None:
    kinds = PIZZATRON_RULES.stamp_kinds_for_run(
        PizzatronRunSummary(
            mode=PizzatronMode.NORMAL,
            correct_count=40,
            mistake_count=0,
            specialty_counts={
                PizzatronOrderKind.HOT_SAUCE_SHRIMP: 3,
                PizzatronOrderKind.HOT_SAUCE_SQUID: 3,
            },
        )
    )
    assert PizzatronStampKind.CHEFS_HAT in kinds
    assert PizzatronStampKind.PIZZA_CHEF in kinds
    assert PizzatronStampKind.PIZZA_MASTER in kinds
    assert PizzatronStampKind.SPICE_SEA in kinds
    assert PizzatronStampKind.FIERY_SQUIDS in kinds
    assert PizzatronStampKind.DESSERT_CHEF not in kinds
    assert PizzatronStampKind.JUST_DESSERT not in kinds
    ids = PIZZATRON_RULES.stamp_ids_for_kinds(kinds)
    assert 396 in ids and 408 in ids and 398 in ids and 402 in ids

    candy_kinds = PIZZATRON_RULES.stamp_kinds_for_run(
        PizzatronRunSummary(
            mode=PizzatronMode.CANDY,
            correct_count=40,
            mistake_count=0,
            specialty_counts={
                PizzatronOrderKind.CHOCOLATE_JELLYBEAN: 3,
                PizzatronOrderKind.PINK_SAUCE_MARSHMALLOW: 3,
            },
        )
    )
    assert PizzatronStampKind.JUST_DESSERT in candy_kinds
    assert PizzatronStampKind.DESSERT_CHEF in candy_kinds
    assert PizzatronStampKind.COCOA_BEANS in candy_kinds
    assert PizzatronStampKind.CANDY_LAND in candy_kinds
    assert PizzatronStampKind.PIZZA_MASTER not in candy_kinds

    fiasco = PIZZATRON_RULES.stamp_kinds_for_run(
        PizzatronRunSummary(mistake_count=3, correct_count=0)
    )
    assert PizzatronStampKind.FOOD_FIASCO in fiasco
    assert PizzatronStampKind.CHEFS_HAT not in fiasco


def test_settle_bound_stamp_group_no_double_without_ownership() -> None:
    settle = PIZZATRON_RULES.settle(120)
    assert settle.coins == 12
    assert settle.doubled is False
    assert settle.stamp_info.as_parts() == ("", 0, 10, 0)


def test_settle_all_stamps_doubles_coins() -> None:
    rules = PizzatronRules(stamp_ids=(392, 394))
    settle = rules.settle(
        100,
        owned_stamp_ids=(392, 394, 99),
        recent_stamp_ids=(394,),
        total_stamps=3,
    )
    assert settle.coins == 20  # round(100/10)=10 → ×2
    assert settle.doubled is True
    assert settle.stamp_info.recent_stamp_ids == "394"
    assert settle.stamp_info.stamps_collected == 2
    assert settle.stamp_info.stamps_total == 2
    assert settle.stamp_info.total_stamps == 3


def test_score_rejected_over_client_cap() -> None:
    with pytest.raises(MatchError) as exc:
        PIZZATRON_RULES.coins_for_score(PIZZATRON_RULES.max_client_score + 1)
    assert exc.value.kind is MatchFailureKind.SCORE_REJECTED


@pytest.mark.asyncio
async def test_session_score_emits_stamp_end_screen() -> None:
    engine = WorldEngine(world_id="1", capacity=50)
    assert engine.games is not None
    session = memory_session("a", _player(1))
    await engine.rooms.join(session, 100)
    entered = await engine.games.enter(session, 910)
    assert not isinstance(entered, MatchError)
    assert entered.session.definition.rules_key == SoloGameRulesKey.PIZZATRON.value
    assert entered.session.definition.stamp_ids == PIZZATRON_STAMP_IDS

    session.outbound.clear()
    scored = await engine.games.score(session, 120)
    assert not isinstance(scored, MatchError)
    assert scored.coins == 12
    assert scored.packet.encode() == (
        GameOverPacket(
            room_id=910,
            coins=12,
            recent_stamp_ids="",
            stamps_collected=0,
            stamps_total=10,
            total_stamps=0,
        ).encode()
    )


@pytest.mark.asyncio
async def test_session_score_doubles_when_stamp_group_complete() -> None:
    stamps = StampService(store=MemoryStampStore())
    stamps.bind_catalog(
        (
            StampCatalogEntry(id=392, category_id=54, name="Food Fiasco"),
            StampCatalogEntry(id=394, category_id=54, name="Just Dessert"),
        )
    )
    await stamps.earn(1, 392)
    await stamps.earn(1, 394)

    engine = WorldEngine(world_id="1", capacity=50, stamps=stamps)
    assert engine.games is not None
    engine.games.register(PIZZATRON.model_copy(update={"stamp_ids": (392, 394)}))
    session = memory_session("a", _player(1))
    await engine.rooms.join(session, 100)
    await engine.games.enter(session, 910)
    session.outbound.clear()
    scored = await engine.games.score(session, 100)
    assert not isinstance(scored, MatchError)
    assert scored.coins == 20
    assert scored.packet.encode() == (
        GameOverPacket(
            room_id=910,
            coins=20,
            recent_stamp_ids="392|394",
            stamps_collected=2,
            stamps_total=2,
            total_stamps=2,
        ).encode()
    )


@pytest.mark.asyncio
@pytest.mark.parametrize("capability", [Capability.AS2, Capability.AS3])
async def test_pizzatron_xt_join_score_leave_stamp_zo(
    capability: Capability,
) -> None:
    engine = WorldEngine(world_id="1", capacity=50)
    router = build_world_router()
    session = memory_session("a", _player(1, capability=capability))
    session.phase = ConnectionPhase.WORLD
    await engine.rooms.join(session, 100)
    session.outbound.clear()
    deps = HandlerDeps().bind(session, engine)

    await router.dispatch(
        ConnectionPhase.WORLD,
        decode_packet(
            DualXtPacket(
                category=XtCategory.JOIN,
                handler=JoinAction.JOIN_GAME,
                room_id=-1,
                args=(910,),
            ).encode()
        ),
        deps,
    )
    assert session.player is not None
    assert session.player.playing is True
    assert engine.rooms.room_of(1) is engine.rooms.get_by_ext(910)

    session.outbound.clear()
    await router.dispatch(
        ConnectionPhase.WORLD,
        decode_packet(
            DualXtPacket(
                category=XtCategory.WADDLE,
                handler=WaddleAction.GAME_OVER,
                room_id=-1,
                args=(120,),
            ).encode()
        ),
        deps,
    )
    expected = GameOverPacket(
        room_id=910,
        coins=12,
        recent_stamp_ids="",
        stamps_collected=0,
        stamps_total=10,
        total_stamps=0,
    )
    assert expected.encode() in session.outbound
    assert expected.encode() == "%xt%zo%910%12%%0%10%0%"
    assert engine.economy is not None
    assert await engine.economy.balance(1) == 12

    session.outbound.clear()
    await router.dispatch(
        ConnectionPhase.WORLD,
        decode_packet(
            DualXtPacket(
                category=XtCategory.WADDLE,
                handler=WaddleAction.LEAVE_GAME,
                room_id=-1,
                args=(),
            ).encode()
        ),
        deps,
    )
    assert session.player.playing is False
    assert engine.rooms.room_of(1) is engine.rooms.get_by_ext(100)


def test_game_over_packet_stamp_form_for_pizzatron() -> None:
    assert (
        GameOverPacket(
            room_id=910,
            coins=12,
            recent_stamp_ids="",
            stamps_collected=0,
            stamps_total=10,
            total_stamps=0,
        ).encode()
        == "%xt%zo%910%12%%0%10%0%"
    )
