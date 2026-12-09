"""Aqua Grabber score / rules / stamps surface — domain + AS2/AS3 XT."""

from __future__ import annotations

import pytest

from timesio.domain.games.aqua_grabber import (
    AQUA_GRABBER,
    AQUA_GRABBER_ROOM_EXT_ID,
    AQUA_GRABBER_RULES,
    AQUA_GRABBER_STAMP_GROUP_ID,
    AQUA_GRABBER_STAMP_IDS,
    AQUA_GRABBER_WHITE_PEARL_COUNT,
    AquaGrabberPickup,
    AquaGrabberRules,
    AquaGrabberRunSummary,
)
from timesio.domain.player import PlayerRuntime
from timesio.domain.session import memory_session
from timesio.domain.stamp import MemoryStampStore, StampCatalogEntry, StampService
from timesio.domain.world import WorldEngine
from timesio.enums import (
    AquaGrabberArea,
    AquaGrabberMission,
    AquaGrabberStampKind,
    AquaGrabberTreasure,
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


def test_definition_binds_rules_key_divide_and_timeline_stamps() -> None:
    assert AQUA_GRABBER.room_ext_id == AQUA_GRABBER_ROOM_EXT_ID
    assert AQUA_GRABBER.rules_key == SoloGameRulesKey.AQUA_GRABBER.value
    assert AQUA_GRABBER.score_mode.value == "divide_by_ten"
    assert AQUA_GRABBER.stamp_ids == AQUA_GRABBER_STAMP_IDS
    assert len(AQUA_GRABBER.stamp_ids) == 20
    assert AQUA_GRABBER_RULES.stamp_group_id == AQUA_GRABBER_STAMP_GROUP_ID
    assert AQUA_GRABBER_RULES.coins_for_treasure(AquaGrabberTreasure.GRAND_PEARL) == 300
    assert AQUA_GRABBER_RULES.coins_for_treasure(AquaGrabberTreasure.WHITE_PEARL) == 25
    assert AQUA_GRABBER_RULES.coins_for_treasure(AquaGrabberTreasure.WORM) == 0


def test_wiki_coins_and_client_score_encoding() -> None:
    rules = AQUA_GRABBER_RULES
    clam = AquaGrabberRunSummary(
        area=AquaGrabberArea.CLAM_WATERS,
        pickups=(
            AquaGrabberPickup(AquaGrabberTreasure.WHITE_PEARL, 4),
            AquaGrabberPickup(AquaGrabberTreasure.BLACK_PEARL),
            AquaGrabberPickup(AquaGrabberTreasure.GRAND_PEARL),
        ),
        level_completed=True,
    )
    # 4×25 + 50 + 300 = 450 wiki coins → client 4500 → settle 450
    assert rules.wiki_coins_for_run(clam) == 450
    assert rules.client_score_for_run(clam) == 4500
    assert rules.coins_for_score(4500) == 450

    soda = AquaGrabberRunSummary(
        area=AquaGrabberArea.SODA_SEAS,
        pickups=(
            AquaGrabberPickup(AquaGrabberTreasure.CREAM_SODA_BARREL, 5),
            AquaGrabberPickup(AquaGrabberTreasure.AMETHYST),
            AquaGrabberPickup(AquaGrabberTreasure.EMERALD),
            AquaGrabberPickup(AquaGrabberTreasure.FLUFFY),
            AquaGrabberPickup(AquaGrabberTreasure.MULLET),
        ),
        level_completed=True,
    )
    # 250 + 600 + 500 + 200 + 1000 = 2550
    assert rules.wiki_coins_for_run(soda) == 2550
    assert rules.client_score_for_run(soda) == 25_500


def test_emerald_and_crab_gold_mutually_exclusive() -> None:
    run = AquaGrabberRunSummary(
        area=AquaGrabberArea.SODA_SEAS,
        pickups=(
            AquaGrabberPickup(AquaGrabberTreasure.EMERALD),
            AquaGrabberPickup(AquaGrabberTreasure.CRAB_GOLD, 1),
        ),
    )
    with pytest.raises(MatchError) as exc:
        AQUA_GRABBER_RULES.wiki_coins_for_run(run)
    assert exc.value.kind is MatchFailureKind.SCORE_REJECTED


def test_stamp_kinds_clam_and_soda() -> None:
    clam = AquaGrabberRunSummary(
        area=AquaGrabberArea.CLAM_WATERS,
        mission=AquaGrabberMission.COMPRESSED_AIR,
        pickups=(
            AquaGrabberPickup(AquaGrabberTreasure.WHITE_PEARL, AQUA_GRABBER_WHITE_PEARL_COUNT),
            AquaGrabberPickup(AquaGrabberTreasure.BLACK_PEARL),
            AquaGrabberPickup(AquaGrabberTreasure.GRAND_PEARL),
        ),
        lives_lost=0,
        level_completed=True,
        pink_puffle=True,
        bubble_caught=True,
        spotted_squid=True,
    )
    kinds = AQUA_GRABBER_RULES.stamp_kinds_for_run(clam)
    assert AquaGrabberStampKind.SQUID_SPOTTER in kinds
    assert AquaGrabberStampKind.AQUA_PUFFLE in kinds
    assert AquaGrabberStampKind.BUBBLE_CATCH in kinds
    assert AquaGrabberStampKind.CLAM_SUCCESS in kinds
    assert AquaGrabberStampKind.CLAM_MASTER in kinds
    assert AquaGrabberStampKind.PEARL_CAPTURE in kinds
    assert AquaGrabberStampKind.CLAM_TREASURE in kinds
    assert AquaGrabberStampKind.CLAM_COMPRESS in kinds
    assert AquaGrabberStampKind.CLAM_PRESSURE in kinds

    soda = AquaGrabberRunSummary(
        area=AquaGrabberArea.SODA_SEAS,
        mission=AquaGrabberMission.TIME_TRIAL,
        pickups=(
            AquaGrabberPickup(AquaGrabberTreasure.CREAM_SODA_BARREL, 5),
            AquaGrabberPickup(AquaGrabberTreasure.AMETHYST),
            AquaGrabberPickup(AquaGrabberTreasure.EMERALD),
            AquaGrabberPickup(AquaGrabberTreasure.WORM),
            AquaGrabberPickup(AquaGrabberTreasure.FLUFFY),
            AquaGrabberPickup(AquaGrabberTreasure.MULLET),
        ),
        lives_lost=0,
        level_completed=True,
    )
    kinds = AQUA_GRABBER_RULES.stamp_kinds_for_run(soda)
    assert AquaGrabberStampKind.SODA_SUCCESS in kinds
    assert AquaGrabberStampKind.SODA_MASTER in kinds
    assert AquaGrabberStampKind.GET_THE_WORM in kinds
    assert AquaGrabberStampKind.GET_FLUFFY in kinds
    assert AquaGrabberStampKind.SODA_TREASURE in kinds
    assert AquaGrabberStampKind.CRABS_TREASURE in kinds
    assert AquaGrabberStampKind.MULLET_CAPTURE in kinds
    assert AquaGrabberStampKind.SODA_TIMER in kinds
    ids = AQUA_GRABBER_RULES.stamp_ids_for_kinds(kinds)
    assert 92 in ids and 91 in ids and 89 in ids


def test_settle_bound_stamp_group_no_double_without_ownership() -> None:
    settle = AQUA_GRABBER_RULES.settle(800)
    assert settle.coins == 80
    assert settle.doubled is False
    assert settle.stamp_info.as_parts() == ("", 0, 20, 0)


def test_settle_all_stamps_doubles_coins() -> None:
    rules = AquaGrabberRules(stamp_ids=(72, 73))
    settle = rules.settle(
        1000,
        owned_stamp_ids=(72, 73, 80),
        recent_stamp_ids=(73,),
        total_stamps=3,
    )
    assert settle.coins == 200  # round(1000/10)=100 → ×2
    assert settle.doubled is True
    assert settle.stamp_info.recent_stamp_ids == "73"
    assert settle.stamp_info.stamps_collected == 2
    assert settle.stamp_info.stamps_total == 2
    assert settle.stamp_info.total_stamps == 3


def test_score_rejected_over_client_cap() -> None:
    with pytest.raises(MatchError) as exc:
        AQUA_GRABBER_RULES.coins_for_score(AQUA_GRABBER_RULES.max_client_score + 1)
    assert exc.value.kind is MatchFailureKind.SCORE_REJECTED


@pytest.mark.asyncio
async def test_session_score_emits_stamp_end_screen() -> None:
    engine = WorldEngine(world_id="1", capacity=50)
    assert engine.games is not None
    session = memory_session("a", _player(1))
    await engine.rooms.join(session, 100)
    entered = await engine.games.enter(session, 916)
    assert not isinstance(entered, MatchError)
    assert entered.session.definition.rules_key == SoloGameRulesKey.AQUA_GRABBER.value
    assert entered.session.definition.stamp_ids == AQUA_GRABBER_STAMP_IDS

    session.outbound.clear()
    scored = await engine.games.score(session, 800)
    assert not isinstance(scored, MatchError)
    assert scored.coins == 80
    assert scored.packet.encode() == (
        GameOverPacket(
            room_id=916,
            coins=80,
            recent_stamp_ids="",
            stamps_collected=0,
            stamps_total=20,
            total_stamps=0,
        ).encode()
    )


@pytest.mark.asyncio
async def test_session_score_doubles_when_stamp_group_complete() -> None:
    stamps = StampService(store=MemoryStampStore())
    stamps.bind_catalog(
        (
            StampCatalogEntry(id=72, category_id=13, name="Squid Spotter"),
            StampCatalogEntry(id=73, category_id=13, name="Aqua Puffle"),
        )
    )
    await stamps.earn(1, 72)
    await stamps.earn(1, 73)

    engine = WorldEngine(world_id="1", capacity=50, stamps=stamps)
    assert engine.games is not None
    engine.games.register(AQUA_GRABBER.model_copy(update={"stamp_ids": (72, 73)}))
    session = memory_session("a", _player(1))
    await engine.rooms.join(session, 100)
    await engine.games.enter(session, 916)
    session.outbound.clear()
    scored = await engine.games.score(session, 1000)
    assert not isinstance(scored, MatchError)
    assert scored.coins == 200
    assert scored.packet.encode() == (
        GameOverPacket(
            room_id=916,
            coins=200,
            recent_stamp_ids="72|73",
            stamps_collected=2,
            stamps_total=2,
            total_stamps=2,
        ).encode()
    )


@pytest.mark.asyncio
@pytest.mark.parametrize("capability", [Capability.AS2, Capability.AS3])
async def test_aqua_grabber_xt_join_score_leave_stamp_zo(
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
                args=(916,),
            ).encode()
        ),
        deps,
    )
    assert session.player is not None
    assert session.player.playing is True
    assert engine.rooms.room_of(1) is engine.rooms.get_by_ext(916)

    session.outbound.clear()
    await router.dispatch(
        ConnectionPhase.WORLD,
        decode_packet(
            DualXtPacket(
                category=XtCategory.WADDLE,
                handler=WaddleAction.GAME_OVER,
                room_id=-1,
                args=(800,),
            ).encode()
        ),
        deps,
    )
    expected = GameOverPacket(
        room_id=916,
        coins=80,
        recent_stamp_ids="",
        stamps_collected=0,
        stamps_total=20,
        total_stamps=0,
    )
    assert expected.encode() in session.outbound
    assert expected.encode() == "%xt%zo%916%80%%0%20%0%"
    assert engine.economy is not None
    assert await engine.economy.balance(1) == 80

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


def test_game_over_packet_stamp_form_for_aqua_grabber() -> None:
    assert (
        GameOverPacket(
            room_id=916,
            coins=80,
            recent_stamp_ids="",
            stamps_collected=0,
            stamps_total=20,
            total_stamps=0,
        ).encode()
        == "%xt%zo%916%80%%0%20%0%"
    )
