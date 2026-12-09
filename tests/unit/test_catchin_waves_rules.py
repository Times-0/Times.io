"""Catchin' Waves score / rules / stamps surface — domain + AS2/AS3 XT."""

from __future__ import annotations

import pytest

from timesio.domain.games.catchin_waves import (
    CATCHIN_WAVES,
    CATCHIN_WAVES_MAX_TUBE_COMBO,
    CATCHIN_WAVES_ROOM_EXT_ID,
    CATCHIN_WAVES_RULES,
    CATCHIN_WAVES_STAMP_GROUP_ID,
    CATCHIN_WAVES_STAMP_IDS,
    CATCHIN_WAVES_SURVIVAL_BONUS_COINS,
    CATCHIN_WAVES_SURVIVAL_SHARK_POINTS,
    CATCHIN_WAVES_TRICK_STAR_COUNT,
    CatchinWavesRules,
    CatchinWavesRunSummary,
    CatchinWavesTrickEvent,
)
from timesio.domain.player import PlayerRuntime
from timesio.domain.session import memory_session
from timesio.domain.stamp import MemoryStampStore, StampCatalogEntry, StampService
from timesio.domain.world import WorldEngine
from timesio.enums import (
    Capability,
    CatchinWavesMode,
    CatchinWavesStampKind,
    CatchinWavesTrick,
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


def test_definition_binds_rules_key_divide_and_timeline_stamps() -> None:
    assert CATCHIN_WAVES.room_ext_id == CATCHIN_WAVES_ROOM_EXT_ID
    assert CATCHIN_WAVES.rules_key == SoloGameRulesKey.CATCHIN_WAVES.value
    assert CATCHIN_WAVES.score_mode.value == "divide_by_ten"
    assert CATCHIN_WAVES.stamp_ids == CATCHIN_WAVES_STAMP_IDS
    assert len(CATCHIN_WAVES.stamp_ids) == 22
    assert CATCHIN_WAVES_RULES.stamp_group_id == CATCHIN_WAVES_STAMP_GROUP_ID
    assert CATCHIN_WAVES_RULES.base_points_for_trick(CatchinWavesTrick.ICEBREAKER) == 20
    assert CATCHIN_WAVES_RULES.base_points_for_trick(CatchinWavesTrick.AERIAL_UP) == 10


def test_trick_points_and_survival_bonus_encoding() -> None:
    rules = CATCHIN_WAVES_RULES
    run = CatchinWavesRunSummary(
        tricks=(
            CatchinWavesTrickEvent(CatchinWavesTrick.ICEBREAKER),
            CatchinWavesTrickEvent(CatchinWavesTrick.GRIND, hold_bonus=80),
        ),
        puffle_jump_bonus_points=3,
    )
    # 20 + (20+80) + 3 = 123
    assert rules.points_for_run(run) == 123
    assert rules.client_score_for_run(run) == 123
    assert rules.coins_for_score(123) == 12

    survival = CatchinWavesRunSummary(
        mode=CatchinWavesMode.SURVIVAL,
        survival_distance_points=CATCHIN_WAVES_SURVIVAL_SHARK_POINTS,
        survival_completed=True,
    )
    # 20000 distance + 5000 prize (500 coins × 10) = 25000 → 2500 coins
    assert rules.client_score_for_run(survival) == (
        CATCHIN_WAVES_SURVIVAL_SHARK_POINTS + CATCHIN_WAVES_SURVIVAL_BONUS_COINS * 10
    )
    assert rules.coins_for_score(rules.client_score_for_run(survival)) == (
        2000 + CATCHIN_WAVES_SURVIVAL_BONUS_COINS
    )


def test_stamp_kinds_lesson_competition_survival() -> None:
    lesson = CatchinWavesRunSummary(
        mode=CatchinWavesMode.SURF_LESSON,
        tricks=(CatchinWavesTrickEvent(CatchinWavesTrick.LAZY_WAVE),),
        lesson_finished=True,
        red_puffle=True,
        flip_count=1,
        max_jump_height=8,
        max_grind_combo=100,
        max_tube_combo=100,
        max_spin_count=3,
    )
    kinds = CATCHIN_WAVES_RULES.stamp_kinds_for_run(lesson)
    assert CatchinWavesStampKind.FIRST_TRICK in kinds
    assert CatchinWavesStampKind.GRADUATE in kinds
    assert CatchinWavesStampKind.PUFFLE_SURFIN in kinds
    assert CatchinWavesStampKind.EASY_FLIP in kinds
    assert CatchinWavesStampKind.EASY_JUMP in kinds
    assert CatchinWavesStampKind.EASY_GRIND in kinds
    assert CatchinWavesStampKind.EASY_TUBE in kinds
    assert CatchinWavesStampKind.EASY_SPIN in kinds

    competition = CatchinWavesRunSummary(
        mode=CatchinWavesMode.COMPETITION,
        competition_place=1,
        red_puffle=True,
        flip_count=10,
        max_jump_height=20,
        max_grind_combo=1200,
        max_tube_combo=CATCHIN_WAVES_MAX_TUBE_COMBO,
        max_spin_count=10,
        tricks=tuple(CatchinWavesTrickEvent(trick) for trick in CatchinWavesTrick),
    )
    kinds = CATCHIN_WAVES_RULES.stamp_kinds_for_run(competition)
    assert len(CATCHIN_WAVES_RULES.distinct_tricks(competition.tricks)) == 15
    assert CatchinWavesStampKind.TRICK_STAR in kinds
    assert CatchinWavesStampKind.FIRST_PLACE in kinds
    assert CatchinWavesStampKind.PODIUM_PUFFLE in kinds
    assert CatchinWavesStampKind.MAX_FLIPS in kinds
    assert CatchinWavesStampKind.HIGH_JUMP in kinds
    assert CatchinWavesStampKind.MAX_GRIND in kinds
    assert CatchinWavesStampKind.MAX_TUBE in kinds
    assert CatchinWavesStampKind.MAX_SPIN in kinds
    assert CatchinWavesStampKind.SUPER_TUBE in kinds
    assert CatchinWavesStampKind.SUPER_GRIND in kinds
    assert CatchinWavesStampKind.FLIP_STAR in kinds
    ids = CATCHIN_WAVES_RULES.stamp_ids_for_kinds(kinds)
    assert 99 in ids and 108 in ids and 111 in ids

    survival = CatchinWavesRunSummary(
        mode=CatchinWavesMode.SURVIVAL,
        survival_completed=True,
        spotted_shark=True,
        survival_distance_points=CATCHIN_WAVES_SURVIVAL_SHARK_POINTS,
    )
    kinds = CATCHIN_WAVES_RULES.stamp_kinds_for_run(survival)
    assert CatchinWavesStampKind.SHARK in kinds
    assert CatchinWavesStampKind.SURVIVOR in kinds


def test_trick_star_threshold() -> None:
    tricks = tuple(CatchinWavesTrickEvent(trick) for trick in list(CatchinWavesTrick)[:12])
    assert len(tricks) < CATCHIN_WAVES_TRICK_STAR_COUNT
    kinds = CATCHIN_WAVES_RULES.stamp_kinds_for_run(CatchinWavesRunSummary(tricks=tricks))
    assert CatchinWavesStampKind.TRICK_STAR not in kinds
    assert CatchinWavesStampKind.FIRST_TRICK in kinds


def test_settle_bound_stamp_group_no_double_without_ownership() -> None:
    settle = CATCHIN_WAVES_RULES.settle(80)
    assert settle.coins == 8
    assert settle.doubled is False
    assert settle.stamp_info.as_parts() == ("", 0, 22, 0)


def test_settle_all_stamps_doubles_coins() -> None:
    rules = CatchinWavesRules(stamp_ids=(93, 94))
    settle = rules.settle(
        100,
        owned_stamp_ids=(93, 94, 99),
        recent_stamp_ids=(94,),
        total_stamps=3,
    )
    assert settle.coins == 20  # round(100/10)=10 → ×2
    assert settle.doubled is True
    assert settle.stamp_info.recent_stamp_ids == "94"
    assert settle.stamp_info.stamps_collected == 2
    assert settle.stamp_info.stamps_total == 2
    assert settle.stamp_info.total_stamps == 3


def test_score_rejected_over_client_cap() -> None:
    with pytest.raises(MatchError) as exc:
        CATCHIN_WAVES_RULES.coins_for_score(CATCHIN_WAVES_RULES.max_client_score + 1)
    assert exc.value.kind is MatchFailureKind.SCORE_REJECTED


@pytest.mark.asyncio
async def test_session_score_emits_stamp_end_screen() -> None:
    engine = WorldEngine(world_id="1", capacity=50)
    assert engine.games is not None
    session = memory_session("a", _player(1))
    await engine.rooms.join(session, 100)
    entered = await engine.games.enter(session, 912)
    assert not isinstance(entered, MatchError)
    assert entered.session.definition.rules_key == SoloGameRulesKey.CATCHIN_WAVES.value
    assert entered.session.definition.stamp_ids == CATCHIN_WAVES_STAMP_IDS

    session.outbound.clear()
    scored = await engine.games.score(session, 80)
    assert not isinstance(scored, MatchError)
    assert scored.coins == 8
    assert scored.packet.encode() == (
        GameOverPacket(
            room_id=912,
            coins=8,
            recent_stamp_ids="",
            stamps_collected=0,
            stamps_total=22,
            total_stamps=0,
        ).encode()
    )


@pytest.mark.asyncio
async def test_session_score_doubles_when_stamp_group_complete() -> None:
    stamps = StampService(store=MemoryStampStore())
    stamps.bind_catalog(
        (
            StampCatalogEntry(id=93, category_id=15, name="First Trick"),
            StampCatalogEntry(id=94, category_id=15, name="Puffle Surfin'"),
        )
    )
    await stamps.earn(1, 93)
    await stamps.earn(1, 94)

    engine = WorldEngine(world_id="1", capacity=50, stamps=stamps)
    assert engine.games is not None
    engine.games.register(CATCHIN_WAVES.model_copy(update={"stamp_ids": (93, 94)}))
    session = memory_session("a", _player(1))
    await engine.rooms.join(session, 100)
    await engine.games.enter(session, 912)
    session.outbound.clear()
    scored = await engine.games.score(session, 100)
    assert not isinstance(scored, MatchError)
    assert scored.coins == 20
    assert scored.packet.encode() == (
        GameOverPacket(
            room_id=912,
            coins=20,
            recent_stamp_ids="93|94",
            stamps_collected=2,
            stamps_total=2,
            total_stamps=2,
        ).encode()
    )


@pytest.mark.asyncio
@pytest.mark.parametrize("capability", [Capability.AS2, Capability.AS3])
async def test_catchin_waves_xt_join_score_leave_stamp_zo(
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
                args=(912,),
            ).encode()
        ),
        deps,
    )
    assert session.player is not None
    assert session.player.playing is True
    assert engine.rooms.room_of(1) is engine.rooms.get_by_ext(912)

    session.outbound.clear()
    await router.dispatch(
        ConnectionPhase.WORLD,
        decode_packet(
            DualXtPacket(
                category=XtCategory.WADDLE,
                handler=WaddleAction.GAME_OVER,
                room_id=-1,
                args=(80,),
            ).encode()
        ),
        deps,
    )
    expected = GameOverPacket(
        room_id=912,
        coins=8,
        recent_stamp_ids="",
        stamps_collected=0,
        stamps_total=22,
        total_stamps=0,
    )
    assert expected.encode() in session.outbound
    assert expected.encode() == "%xt%zo%912%8%%0%22%0%"
    assert engine.economy is not None
    assert await engine.economy.balance(1) == 8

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


def test_game_over_packet_stamp_form_for_catchin_waves() -> None:
    assert (
        GameOverPacket(
            room_id=912,
            coins=8,
            recent_stamp_ids="",
            stamps_collected=0,
            stamps_total=22,
            total_stamps=0,
        ).encode()
        == "%xt%zo%912%8%%0%22%0%"
    )
