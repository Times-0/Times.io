"""Bean Counters score / rules / stamps surface — domain + AS2/AS3 XT."""

from __future__ import annotations

import pytest

from timesio.domain.games.bean_counters import (
    BEAN_COUNTERS,
    BEAN_COUNTERS_BAG_SECRET_COINS_PER_BAG,
    BEAN_COUNTERS_COMPLETION_COIN_BONUS,
    BEAN_COUNTERS_LEVEL_1_BAG_TARGET,
    BEAN_COUNTERS_POINTS_PER_BAG,
    BEAN_COUNTERS_ROOM_EXT_ID,
    BEAN_COUNTERS_RULES,
    BeanCountersObstacle,
    BeanCountersRules,
    BeanCountersRunSummary,
)
from timesio.domain.player import PlayerRuntime
from timesio.domain.session import memory_session
from timesio.domain.stamp import MemoryStampStore, StampCatalogEntry, StampService
from timesio.domain.world import WorldEngine
from timesio.enums import (
    BeanCountersMode,
    BeanCountersStampKind,
    Capability,
    ConnectionPhase,
    JoinAction,
    MatchFailureKind,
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


def test_definition_binds_rules_key_and_empty_classic_stamps() -> None:
    assert BEAN_COUNTERS.room_ext_id == BEAN_COUNTERS_ROOM_EXT_ID
    assert BEAN_COUNTERS.rules_key == SoloGameRulesKey.BEAN_COUNTERS.value
    assert BEAN_COUNTERS.stamp_ids == ()
    assert BEAN_COUNTERS_RULES.level_1_points() == (
        BEAN_COUNTERS_LEVEL_1_BAG_TARGET * BEAN_COUNTERS_POINTS_PER_BAG
    )


def test_obstacles_by_level() -> None:
    rules = BEAN_COUNTERS_RULES
    assert rules.obstacles_for_level(1) == frozenset()
    assert rules.obstacles_for_level(2) == frozenset({BeanCountersObstacle.ANVIL})
    assert rules.obstacles_for_level(3) == frozenset(
        {BeanCountersObstacle.ANVIL, BeanCountersObstacle.FISH}
    )
    assert rules.obstacles_for_level(5) == frozenset(
        {
            BeanCountersObstacle.ANVIL,
            BeanCountersObstacle.FISH,
            BeanCountersObstacle.FLOWER_POT,
        }
    )
    with pytest.raises(ValueError):
        rules.obstacles_for_level(0)


def test_client_score_composition_wiki_bonuses() -> None:
    rules = BEAN_COUNTERS_RULES
    # Level-1 clear only: 20 bags × 5 pts.
    base = rules.client_score_for_run(
        BeanCountersRunSummary(bags_loaded=20, levels_completed=1)
    )
    assert base == 100

    complete = rules.client_score_for_run(
        BeanCountersRunSummary(bags_loaded=20, completed=True)
    )
    assert complete == 100 + BEAN_COUNTERS_COMPLETION_COIN_BONUS * 10
    assert rules.coins_for_score(complete) == 10 + BEAN_COUNTERS_COMPLETION_COIN_BONUS

    secret = rules.client_score_for_run(
        BeanCountersRunSummary(bags_loaded=0, bag_secret_bags=2)
    )
    assert secret == 2 * BEAN_COUNTERS_BAG_SECRET_COINS_PER_BAG * 10
    assert rules.coins_for_score(secret) == 2 * BEAN_COUNTERS_BAG_SECRET_COINS_PER_BAG


def test_stamp_kinds_for_run_remake_surface() -> None:
    rules = BeanCountersRules(
        stamp_kind_ids={
            BeanCountersStampKind.COFFEE_MAKER: 9001,
            BeanCountersStampKind.PERFECT_EMPLOYEE: 9002,
            BeanCountersStampKind.TERTIARY_JELLYBEAN: 9003,
        }
    )
    normal_clear = rules.stamp_kinds_for_run(
        BeanCountersRunSummary(completed=True, lives_remaining=5)
    )
    assert BeanCountersStampKind.COFFEE_MAKER in normal_clear
    assert BeanCountersStampKind.PERFECT_EMPLOYEE in normal_clear
    ids = rules.stamp_ids_for_kinds(normal_clear)
    assert ids == (9001, 9002)

    extreme = rules.stamp_kinds_for_run(
        BeanCountersRunSummary(
            completed=True,
            mode=BeanCountersMode.JELLYBEAN_EXTREME,
        )
    )
    assert BeanCountersStampKind.TERTIARY_JELLYBEAN in extreme
    assert BeanCountersStampKind.JELLYBEANS in extreme


def test_settle_empty_stamp_group_no_double() -> None:
    settle = BEAN_COUNTERS_RULES.settle(55)
    assert settle.coins == 6
    assert settle.doubled is False
    assert settle.stamp_info.as_parts() == ("", 0, 0, 0)


def test_settle_all_stamps_doubles_coins() -> None:
    rules = BeanCountersRules(stamp_ids=(14, 22))
    settle = rules.settle(
        100,
        owned_stamp_ids=(14, 22, 99),
        recent_stamp_ids=(22,),
        total_stamps=3,
    )
    assert settle.coins == 20  # round(100/10)=10 → ×2
    assert settle.doubled is True
    assert settle.stamp_info.recent_stamp_ids == "22"
    assert settle.stamp_info.stamps_collected == 2
    assert settle.stamp_info.stamps_total == 2
    assert settle.stamp_info.total_stamps == 3


def test_score_rejected_over_client_cap() -> None:
    with pytest.raises(MatchError) as exc:
        BEAN_COUNTERS_RULES.coins_for_score(BEAN_COUNTERS_RULES.max_client_score + 1)
    assert exc.value.kind is MatchFailureKind.SCORE_REJECTED


@pytest.mark.asyncio
async def test_session_score_emits_stamp_end_screen() -> None:
    engine = WorldEngine(world_id="1", capacity=50)
    assert engine.games is not None
    session = memory_session("a", _player(1))
    await engine.rooms.join(session, 100)
    entered = await engine.games.enter(session, 901)
    assert not isinstance(entered, MatchError)
    assert entered.session.definition.rules_key == SoloGameRulesKey.BEAN_COUNTERS.value

    session.outbound.clear()
    scored = await engine.games.score(session, 55)
    assert not isinstance(scored, MatchError)
    assert scored.coins == 6
    assert scored.packet.encode() == (
        GameOverPacket(
            room_id=901,
            coins=6,
            recent_stamp_ids="",
            stamps_collected=0,
            stamps_total=0,
            total_stamps=0,
        ).encode()
    )


@pytest.mark.asyncio
async def test_session_score_doubles_when_stamp_group_complete() -> None:
    stamps = StampService(store=MemoryStampStore())
    stamps.bind_catalog(
        (
            StampCatalogEntry(id=14, category_id=1, name="A"),
            StampCatalogEntry(id=22, category_id=1, name="B"),
        )
    )
    await stamps.earn(1, 14)
    await stamps.earn(1, 22)

    engine = WorldEngine(world_id="1", capacity=50, stamps=stamps)
    assert engine.games is not None
    engine.games.register(
        BEAN_COUNTERS.model_copy(update={"stamp_ids": (14, 22)})
    )
    session = memory_session("a", _player(1))
    await engine.rooms.join(session, 100)
    await engine.games.enter(session, 901)
    session.outbound.clear()
    scored = await engine.games.score(session, 100)
    assert not isinstance(scored, MatchError)
    assert scored.coins == 20
    assert "14|22" in scored.packet.encode() or "22|14" in scored.packet.encode()
    assert scored.packet.encode() == (
        GameOverPacket(
            room_id=901,
            coins=20,
            recent_stamp_ids="14|22",
            stamps_collected=2,
            stamps_total=2,
            total_stamps=2,
        ).encode()
    )


@pytest.mark.asyncio
@pytest.mark.parametrize("capability", [Capability.AS2, Capability.AS3])
async def test_bean_counters_xt_join_score_leave_stamp_zo(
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
                args=(901,),
            ).encode()
        ),
        deps,
    )
    assert session.player is not None
    assert session.player.playing is True
    assert engine.rooms.room_of(1) is engine.rooms.get_by_ext(901)

    session.outbound.clear()
    await router.dispatch(
        ConnectionPhase.WORLD,
        decode_packet(
            DualXtPacket(
                category=XtCategory.WADDLE,
                handler=WaddleAction.GAME_OVER,
                room_id=-1,
                args=(55,),
            ).encode()
        ),
        deps,
    )
    expected = GameOverPacket(
        room_id=901,
        coins=6,
        recent_stamp_ids="",
        stamps_collected=0,
        stamps_total=0,
        total_stamps=0,
    )
    assert expected.encode() in session.outbound
    # AS2/AS3 share the same ``zo`` stamp layout for this surface.
    assert expected.encode() == "%xt%zo%901%6%%0%0%0%"
    assert engine.economy is not None
    assert await engine.economy.balance(1) == 6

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


def test_game_over_packet_short_vs_stamp_form() -> None:
    assert GameOverPacket(room_id=900, coins=12).encode() == "%xt%zo%900%12%"
    assert (
        GameOverPacket(
            room_id=901,
            coins=6,
            recent_stamp_ids="",
            stamps_collected=0,
            stamps_total=0,
            total_stamps=0,
        ).encode()
        == "%xt%zo%901%6%%0%0%0%"
    )
    assert (
        GameOverPacket(
            room_id=901,
            coins=20,
            recent_stamp_ids="14|22",
            stamps_collected=2,
            stamps_total=2,
            total_stamps=5,
        ).encode()
        == "%xt%zo%901%20%14|22%2%2%5%"
    )
