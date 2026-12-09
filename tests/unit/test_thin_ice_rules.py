"""Thin Ice score / rules / stamps surface — domain + AS2/AS3 XT."""

from __future__ import annotations

import pytest

from timesio.domain.games.thin_ice import (
    THIN_ICE,
    THIN_ICE_COIN_BAG_POINTS,
    THIN_ICE_ICE_BONUS_TILES,
    THIN_ICE_LEVEL_COUNT,
    THIN_ICE_MAX_COIN_BAGS,
    THIN_ICE_MAX_TILES,
    THIN_ICE_ROOM_EXT_ID,
    THIN_ICE_RULES,
    THIN_ICE_STAMP_GROUP_ID,
    THIN_ICE_STAMP_IDS,
    ThinIceLevelResult,
    ThinIceRules,
    ThinIceRunSummary,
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
    SoloGameRulesKey,
    ThinIceStampKind,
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
    assert THIN_ICE.room_ext_id == THIN_ICE_ROOM_EXT_ID
    assert THIN_ICE.rules_key == SoloGameRulesKey.THIN_ICE.value
    assert THIN_ICE.score_mode.value == "divide_by_ten"
    assert THIN_ICE.stamp_ids == THIN_ICE_STAMP_IDS
    assert len(THIN_ICE.stamp_ids) == 9
    assert THIN_ICE_RULES.stamp_group_id == THIN_ICE_STAMP_GROUP_ID
    assert THIN_ICE_RULES.level_count == THIN_ICE_LEVEL_COUNT
    assert THIN_ICE_RULES.ice_bonus_tiles == THIN_ICE_ICE_BONUS_TILES


def test_level_tile_multipliers_and_coin_bags() -> None:
    rules = THIN_ICE_RULES
    plain = ThinIceLevelResult(tiles_melted=10)
    solved = ThinIceLevelResult(tiles_melted=10, solved=True)
    first = ThinIceLevelResult(tiles_melted=10, solved=True, first_try=True, coin_bags=2)

    assert rules.points_for_level(plain) == 10
    assert rules.points_for_level(solved) == 20
    assert rules.points_for_level(first) == 30 + 2 * THIN_ICE_COIN_BAG_POINTS

    with pytest.raises(MatchError) as exc:
        rules.points_for_level(ThinIceLevelResult(tiles_melted=5, first_try=True))
    assert exc.value.kind is MatchFailureKind.SCORE_REJECTED


def test_perfect_run_score_matches_help_force_ceiling() -> None:
    """2079×3 + 33×100 = 9537 → Timeline round(/10) = 954 coins."""
    rules = THIN_ICE_RULES
    run = ThinIceRunSummary(
        levels=(
            ThinIceLevelResult(
                tiles_melted=THIN_ICE_MAX_TILES,
                solved=True,
                first_try=True,
            ),
        ),
        coin_bags=THIN_ICE_MAX_COIN_BAGS,
    )
    score = rules.client_score_for_run(run)
    assert score == THIN_ICE_MAX_TILES * 3 + THIN_ICE_MAX_COIN_BAGS * THIN_ICE_COIN_BAG_POINTS
    assert score == 9537
    assert rules.coins_for_score(score) == 954


def test_stamp_kinds_for_run_wiki_surface() -> None:
    solved_levels = tuple(
        ThinIceLevelResult(tiles_melted=100, solved=True, first_try=True)
        for _ in range(THIN_ICE_LEVEL_COUNT)
    )
    kinds = THIN_ICE_RULES.stamp_kinds_for_run(
        ThinIceRunSummary(
            levels=solved_levels,
            coin_bags=THIN_ICE_MAX_COIN_BAGS,
            found_iced_treasure=True,
            blocks_pushed_correct=True,
        )
    )
    assert ThinIceStampKind.ONE_COIN_BAG in kinds
    assert ThinIceStampKind.THREE_COIN_BAGS in kinds
    assert ThinIceStampKind.SIX_COIN_BAGS in kinds
    assert ThinIceStampKind.TEN_COIN_BAGS in kinds
    assert ThinIceStampKind.ALL_COIN_BAGS in kinds
    assert ThinIceStampKind.ICE_BONUS in kinds  # 19×100 = 1900 ≥ 480
    assert ThinIceStampKind.ICED_TREASURE in kinds
    assert ThinIceStampKind.ICE_TREKKER in kinds
    assert ThinIceStampKind.ICE_MASTER in kinds
    ids = THIN_ICE_RULES.stamp_ids_for_kinds(kinds)
    assert set(ids) == set(THIN_ICE_STAMP_IDS)


def test_settle_bound_stamp_group_no_double_without_ownership() -> None:
    settle = THIN_ICE_RULES.settle(55)
    assert settle.coins == 6
    assert settle.doubled is False
    assert settle.stamp_info.as_parts() == ("", 0, 9, 0)


def test_settle_all_stamps_doubles_coins() -> None:
    rules = ThinIceRules(stamp_ids=(63, 71))
    settle = rules.settle(
        100,
        owned_stamp_ids=(63, 71, 99),
        recent_stamp_ids=(71,),
        total_stamps=3,
    )
    assert settle.coins == 20  # round(100/10)=10 → ×2
    assert settle.doubled is True
    assert settle.stamp_info.recent_stamp_ids == "71"
    assert settle.stamp_info.stamps_collected == 2
    assert settle.stamp_info.stamps_total == 2
    assert settle.stamp_info.total_stamps == 3


def test_score_rejected_over_client_cap() -> None:
    with pytest.raises(MatchError) as exc:
        THIN_ICE_RULES.coins_for_score(THIN_ICE_RULES.max_client_score + 1)
    assert exc.value.kind is MatchFailureKind.SCORE_REJECTED


@pytest.mark.asyncio
async def test_session_score_emits_stamp_end_screen() -> None:
    engine = WorldEngine(world_id="1", capacity=50)
    assert engine.games is not None
    session = memory_session("a", _player(1))
    await engine.rooms.join(session, 100)
    entered = await engine.games.enter(session, 909)
    assert not isinstance(entered, MatchError)
    assert entered.session.definition.rules_key == SoloGameRulesKey.THIN_ICE.value
    assert entered.session.definition.stamp_ids == THIN_ICE_STAMP_IDS

    session.outbound.clear()
    scored = await engine.games.score(session, 55)
    assert not isinstance(scored, MatchError)
    assert scored.coins == 6
    assert scored.packet.encode() == (
        GameOverPacket(
            room_id=909,
            coins=6,
            recent_stamp_ids="",
            stamps_collected=0,
            stamps_total=9,
            total_stamps=0,
        ).encode()
    )


@pytest.mark.asyncio
async def test_session_score_doubles_when_stamp_group_complete() -> None:
    stamps = StampService(store=MemoryStampStore())
    stamps.bind_catalog(
        (
            StampCatalogEntry(id=63, category_id=16, name="1 Coin Bag"),
            StampCatalogEntry(id=71, category_id=16, name="Ice Master"),
        )
    )
    await stamps.earn(1, 63)
    await stamps.earn(1, 71)

    engine = WorldEngine(world_id="1", capacity=50, stamps=stamps)
    assert engine.games is not None
    engine.games.register(THIN_ICE.model_copy(update={"stamp_ids": (63, 71)}))
    session = memory_session("a", _player(1))
    await engine.rooms.join(session, 100)
    await engine.games.enter(session, 909)
    session.outbound.clear()
    scored = await engine.games.score(session, 100)
    assert not isinstance(scored, MatchError)
    assert scored.coins == 20
    assert scored.packet.encode() == (
        GameOverPacket(
            room_id=909,
            coins=20,
            recent_stamp_ids="63|71",
            stamps_collected=2,
            stamps_total=2,
            total_stamps=2,
        ).encode()
    )


@pytest.mark.asyncio
@pytest.mark.parametrize("capability", [Capability.AS2, Capability.AS3])
async def test_thin_ice_xt_join_score_leave_stamp_zo(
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
                args=(909,),
            ).encode()
        ),
        deps,
    )
    assert session.player is not None
    assert session.player.playing is True
    assert engine.rooms.room_of(1) is engine.rooms.get_by_ext(909)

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
        room_id=909,
        coins=6,
        recent_stamp_ids="",
        stamps_collected=0,
        stamps_total=9,
        total_stamps=0,
    )
    assert expected.encode() in session.outbound
    assert expected.encode() == "%xt%zo%909%6%%0%9%0%"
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


def test_game_over_packet_stamp_form_for_thin_ice() -> None:
    assert (
        GameOverPacket(
            room_id=909,
            coins=6,
            recent_stamp_ids="",
            stamps_collected=0,
            stamps_total=9,
            total_stamps=0,
        ).encode()
        == "%xt%zo%909%6%%0%9%0%"
    )
