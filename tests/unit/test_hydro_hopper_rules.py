"""Hydro-Hopper score / rules / stamps surface — domain + AS2/AS3 XT."""

from __future__ import annotations

import pytest

from timesio.domain.games.hydro_hopper import (
    HYDRO_HOPPER,
    HYDRO_HOPPER_DODGE_POINTS,
    HYDRO_HOPPER_JUMP_POINTS,
    HYDRO_HOPPER_ROOM_EXT_ID,
    HYDRO_HOPPER_RULES,
    HYDRO_HOPPER_WAKEBOARD_JUMP_POINTS,
    HydroHopperObstacle,
    HydroHopperRules,
    HydroHopperRunSummary,
)
from timesio.domain.player import PlayerRuntime
from timesio.domain.session import memory_session
from timesio.domain.stamp import MemoryStampStore, StampCatalogEntry, StampService
from timesio.domain.world import WorldEngine
from timesio.enums import (
    Capability,
    ConnectionPhase,
    HydroHopperCraft,
    HydroHopperStampKind,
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
    assert HYDRO_HOPPER.room_ext_id == HYDRO_HOPPER_ROOM_EXT_ID
    assert HYDRO_HOPPER.rules_key == SoloGameRulesKey.HYDRO_HOPPER.value
    assert HYDRO_HOPPER.stamp_ids == ()
    assert HYDRO_HOPPER_RULES.dodge_points == HYDRO_HOPPER_DODGE_POINTS
    assert HYDRO_HOPPER_RULES.jump_points == HYDRO_HOPPER_JUMP_POINTS


def test_obstacles_and_buoy_rules() -> None:
    rules = HYDRO_HOPPER_RULES
    level1 = rules.obstacles_for_level(1)
    assert HydroHopperObstacle.BUOY not in level1
    assert HydroHopperObstacle.WOOD_LOG in level1
    level2 = rules.obstacles_for_level(2)
    assert HydroHopperObstacle.BUOY in level2
    assert rules.can_jump(HydroHopperObstacle.WOOD_LOG) is True
    assert rules.can_jump(HydroHopperObstacle.BUOY) is False
    assert rules.life_rings_available(1) is False
    assert rules.life_rings_available(2) is True
    assert rules.apply_life_ring(2) == 3
    assert rules.apply_life_ring(3) == 3
    with pytest.raises(ValueError):
        rules.obstacles_for_level(0)


def test_client_score_dodge_jump_wakeboard() -> None:
    rules = HYDRO_HOPPER_RULES
    tube = rules.client_score_for_run(
        HydroHopperRunSummary(obstacles_dodged=4, obstacles_jumped=3)
    )
    assert tube == 4 * HYDRO_HOPPER_DODGE_POINTS + 3 * HYDRO_HOPPER_JUMP_POINTS
    assert rules.coins_for_score(tube) == round(tube / 10)

    board = rules.client_score_for_run(
        HydroHopperRunSummary(
            obstacles_dodged=0,
            obstacles_jumped=5,
            craft=HydroHopperCraft.WAKEBOARD,
        )
    )
    assert board == 5 * HYDRO_HOPPER_WAKEBOARD_JUMP_POINTS
    assert rules.coins_for_score(board) == 10


def test_stamp_kinds_for_run_remake_surface() -> None:
    rules = HydroHopperRules(
        stamp_kind_ids={
            HydroHopperStampKind.NAUTICAL_NOVICE: 9101,
            HydroHopperStampKind.SAFE_TRAVELS: 9102,
            HydroHopperStampKind.MASTER_NAVIGATOR: 9103,
            HydroHopperStampKind.CRUISING_CHAMP: 9104,
            HydroHopperStampKind.SMOOTH_SAILING: 9105,
        }
    )
    mid = rules.stamp_kinds_for_run(
        HydroHopperRunSummary(
            levels_reached=5,
            life_rings_collected=1,
            lost_a_life=False,
            jumped_at_all=False,
            obstacles_jumped=0,
            obstacles_dodged=1000,
        )
    )
    assert HydroHopperStampKind.NAUTICAL_NOVICE in mid
    assert HydroHopperStampKind.SAFE_TRAVELS in mid
    assert HydroHopperStampKind.EASY_GLIDING in mid
    assert HydroHopperStampKind.BALANCING_ACT in mid
    assert HydroHopperStampKind.SMOOTH_SAILING in mid
    ids = rules.stamp_ids_for_kinds(mid)
    assert 9101 in ids and 9102 in ids and 9105 in ids

    master = rules.stamp_kinds_for_run(
        HydroHopperRunSummary(
            levels_reached=16,
            obstacles_jumped=500,
            max_jump_combo=5,
            recovered_zero_to_three=True,
        )
    )
    assert HydroHopperStampKind.MASTER_NAVIGATOR in master
    assert HydroHopperStampKind.CRUISING_CHAMP in master
    assert HydroHopperStampKind.BUOY_BOUNCER in master
    assert HydroHopperStampKind.CLOSE_CALL in master


def test_settle_empty_stamp_group_no_double() -> None:
    settle = HYDRO_HOPPER_RULES.settle(29)
    assert settle.coins == 3
    assert settle.doubled is False
    assert settle.stamp_info.as_parts() == ("", 0, 0, 0)


def test_settle_all_stamps_doubles_coins() -> None:
    rules = HydroHopperRules(stamp_ids=(14, 22))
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
        HYDRO_HOPPER_RULES.coins_for_score(HYDRO_HOPPER_RULES.max_client_score + 1)
    assert exc.value.kind is MatchFailureKind.SCORE_REJECTED


@pytest.mark.asyncio
async def test_session_score_emits_stamp_end_screen() -> None:
    engine = WorldEngine(world_id="1", capacity=50)
    assert engine.games is not None
    session = memory_session("a", _player(1))
    await engine.rooms.join(session, 100)
    entered = await engine.games.enter(session, 903)
    assert not isinstance(entered, MatchError)
    assert entered.session.definition.rules_key == SoloGameRulesKey.HYDRO_HOPPER.value

    session.outbound.clear()
    scored = await engine.games.score(session, 29)
    assert not isinstance(scored, MatchError)
    assert scored.coins == 3
    assert scored.packet.encode() == (
        GameOverPacket(
            room_id=903,
            coins=3,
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
    engine.games.register(HYDRO_HOPPER.model_copy(update={"stamp_ids": (14, 22)}))
    session = memory_session("a", _player(1))
    await engine.rooms.join(session, 100)
    await engine.games.enter(session, 903)
    session.outbound.clear()
    scored = await engine.games.score(session, 100)
    assert not isinstance(scored, MatchError)
    assert scored.coins == 20
    assert scored.packet.encode() == (
        GameOverPacket(
            room_id=903,
            coins=20,
            recent_stamp_ids="14|22",
            stamps_collected=2,
            stamps_total=2,
            total_stamps=2,
        ).encode()
    )


@pytest.mark.asyncio
@pytest.mark.parametrize("capability", [Capability.AS2, Capability.AS3])
async def test_hydro_hopper_xt_join_score_leave_stamp_zo(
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
                args=(903,),
            ).encode()
        ),
        deps,
    )
    assert session.player is not None
    assert session.player.playing is True
    assert engine.rooms.room_of(1) is engine.rooms.get_by_ext(903)

    session.outbound.clear()
    await router.dispatch(
        ConnectionPhase.WORLD,
        decode_packet(
            DualXtPacket(
                category=XtCategory.WADDLE,
                handler=WaddleAction.GAME_OVER,
                room_id=-1,
                args=(29,),
            ).encode()
        ),
        deps,
    )
    expected = GameOverPacket(
        room_id=903,
        coins=3,
        recent_stamp_ids="",
        stamps_collected=0,
        stamps_total=0,
        total_stamps=0,
    )
    assert expected.encode() in session.outbound
    # AS2/AS3 share the same ``zo`` stamp layout for this surface.
    assert expected.encode() == "%xt%zo%903%3%%0%0%0%"
    assert engine.economy is not None
    assert await engine.economy.balance(1) == 3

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


def test_game_over_packet_stamp_form_for_hydro() -> None:
    assert (
        GameOverPacket(
            room_id=903,
            coins=3,
            recent_stamp_ids="",
            stamps_collected=0,
            stamps_total=0,
            total_stamps=0,
        ).encode()
        == "%xt%zo%903%3%%0%0%0%"
    )
