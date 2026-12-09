"""Ice Fishing score / rules / stamps surface — domain + AS2/AS3 XT."""

from __future__ import annotations

import pytest

from timesio.domain.games.ice_fishing import (
    ICE_FISHING,
    ICE_FISHING_GRAY_FISH_COINS,
    ICE_FISHING_MULLET_BONUS_COINS,
    ICE_FISHING_ROOM_EXT_ID,
    ICE_FISHING_RULES,
    ICE_FISHING_STAMP_IDS,
    ICE_FISHING_YELLOW_FISH_COINS,
    IceFishingRules,
    IceFishingRunSummary,
)
from timesio.domain.player import PlayerRuntime
from timesio.domain.session import memory_session
from timesio.domain.stamp import MemoryStampStore, StampCatalogEntry, StampService
from timesio.domain.world import WorldEngine
from timesio.enums import (
    Capability,
    ConnectionPhase,
    IceFishingCatch,
    IceFishingHazard,
    IceFishingStampKind,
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


def test_definition_binds_rules_key_and_disney_stamp_group() -> None:
    assert ICE_FISHING.room_ext_id == ICE_FISHING_ROOM_EXT_ID
    assert ICE_FISHING.rules_key == SoloGameRulesKey.ICE_FISHING.value
    assert ICE_FISHING.stamp_ids == ICE_FISHING_STAMP_IDS
    assert len(ICE_FISHING.stamp_ids) == 10
    assert ICE_FISHING_RULES.yellow_fish_coins == ICE_FISHING_YELLOW_FISH_COINS


def test_catch_coin_table_and_hazard_unlocks() -> None:
    rules = ICE_FISHING_RULES
    assert rules.coins_for_catch(IceFishingCatch.YELLOW_FISH) == 4
    assert rules.coins_for_catch(IceFishingCatch.GRAY_FISH) == 8
    assert rules.coins_for_catch(IceFishingCatch.MULLET) == 100

    early = rules.hazards_for_fish_caught(0)
    assert IceFishingHazard.JELLYFISH not in early
    assert IceFishingHazard.BARREL in early

    mid = rules.hazards_for_fish_caught(5)
    assert IceFishingHazard.JELLYFISH in mid
    assert IceFishingHazard.SHARK not in mid

    late = rules.hazards_for_fish_caught(19)
    assert IceFishingHazard.SHARK in late
    assert IceFishingHazard.CRAB not in late

    end = rules.hazards_for_fish_caught(37)
    assert IceFishingHazard.CRAB in end
    assert rules.mullet_available(60) is True
    assert rules.mullet_available(59) is False
    assert rules.gray_fish_available(flashing_lure_equipped=True) is True
    assert rules.gray_fish_available(flashing_lure_equipped=False) is False
    with pytest.raises(ValueError):
        rules.hazards_for_fish_caught(-1)


def test_client_score_encodes_wiki_coins_for_timeline_divide() -> None:
    rules = ICE_FISHING_RULES
    yellow = rules.client_score_for_run(
        IceFishingRunSummary(yellow_fish=3)
    )
    assert yellow == 3 * ICE_FISHING_YELLOW_FISH_COINS * rules.score_divisor
    assert rules.coins_for_score(yellow) == 3 * ICE_FISHING_YELLOW_FISH_COINS

    gray = rules.client_score_for_run(
        IceFishingRunSummary(gray_fish=2, flashing_lure_equipped=True)
    )
    assert gray == 2 * ICE_FISHING_GRAY_FISH_COINS * rules.score_divisor
    assert rules.coins_for_score(gray) == 2 * ICE_FISHING_GRAY_FISH_COINS

    mullet = rules.client_score_for_run(
        IceFishingRunSummary(yellow_fish=60, mullet_caught=True)
    )
    assert mullet == (
        60 * ICE_FISHING_YELLOW_FISH_COINS + ICE_FISHING_MULLET_BONUS_COINS
    ) * rules.score_divisor
    assert rules.coins_for_score(mullet) == 60 * 4 + 100


def test_client_score_rejects_invalid_runs() -> None:
    rules = ICE_FISHING_RULES
    with pytest.raises(MatchError) as no_rod:
        rules.client_score_for_run(IceFishingRunSummary(gray_fish=1))
    assert no_rod.value.kind is MatchFailureKind.SCORE_REJECTED

    with pytest.raises(MatchError) as early_mullet:
        rules.client_score_for_run(
            IceFishingRunSummary(yellow_fish=10, mullet_caught=True)
        )
    assert early_mullet.value.kind is MatchFailureKind.SCORE_REJECTED

    with pytest.raises(MatchError) as too_many:
        rules.client_score_for_run(IceFishingRunSummary(yellow_fish=65))
    assert too_many.value.kind is MatchFailureKind.SCORE_REJECTED


def test_stamp_kinds_for_run_disney_surface() -> None:
    rules = ICE_FISHING_RULES
    kinds = rules.stamp_kinds_for_run(
        IceFishingRunSummary(
            yellow_fish=48,
            gray_fish=15,
            mullet_caught=True,
            worms_lost=0,
            jellyfish_shocks=3,
            crab_cuts=3,
            fed_fish_to_shark=True,
            mistake_free_streak=45,
            finished=True,
            flashing_lure_equipped=True,
            elapsed_seconds=240,
        )
    )
    assert IceFishingStampKind.SNACK_ATTACK in kinds
    assert IceFishingStampKind.SHOCK_KING in kinds
    assert IceFishingStampKind.FISHTASTIC in kinds
    assert IceFishingStampKind.WORM_WIN in kinds
    assert IceFishingStampKind.CRAB_CUTS in kinds
    assert IceFishingStampKind.AFISHIONADO in kinds
    assert IceFishingStampKind.GRAY_GOODIES in kinds
    assert IceFishingStampKind.FLY_FISHER in kinds
    assert IceFishingStampKind.PRIZE_MULLET in kinds
    assert IceFishingStampKind.ACE_ANGLER in kinds
    ids = rules.stamp_ids_for_kinds(kinds)
    assert set(ids) == set(ICE_FISHING_STAMP_IDS)


def test_settle_default_group_no_double_until_complete() -> None:
    settle = ICE_FISHING_RULES.settle(40)  # one yellow fish encoded
    assert settle.coins == 4
    assert settle.doubled is False
    assert settle.stamp_info.stamps_collected == 0
    assert settle.stamp_info.stamps_total == 10
    assert settle.stamp_info.as_parts() == ("", 0, 10, 0)


def test_settle_all_stamps_doubles_coins() -> None:
    rules = IceFishingRules()
    settle = rules.settle(
        100,
        owned_stamp_ids=ICE_FISHING_STAMP_IDS,
        recent_stamp_ids=(386,),
        total_stamps=12,
    )
    assert settle.coins == 20  # round(100/10)=10 → ×2
    assert settle.doubled is True
    assert settle.stamp_info.recent_stamp_ids == "386"
    assert settle.stamp_info.stamps_collected == 10
    assert settle.stamp_info.stamps_total == 10
    assert settle.stamp_info.total_stamps == 12


def test_score_rejected_over_client_cap() -> None:
    with pytest.raises(MatchError) as exc:
        ICE_FISHING_RULES.coins_for_score(ICE_FISHING_RULES.max_client_score + 1)
    assert exc.value.kind is MatchFailureKind.SCORE_REJECTED
    with pytest.raises(MatchError) as neg:
        ICE_FISHING_RULES.client_score_for_run(IceFishingRunSummary(yellow_fish=-1))
    assert neg.value.kind is MatchFailureKind.SCORE_REJECTED


def test_settle_rejects_when_doubled_over_max_coins() -> None:
    rules = IceFishingRules(max_coins=15)
    with pytest.raises(MatchError) as exc:
        rules.settle(100, owned_stamp_ids=ICE_FISHING_STAMP_IDS)
    assert exc.value.kind is MatchFailureKind.SCORE_REJECTED


def test_empty_stamp_group_never_doubles() -> None:
    rules = IceFishingRules(stamp_ids=())
    settle = rules.settle(40, owned_stamp_ids=(372,))
    assert settle.doubled is False
    assert settle.coins == 4
    assert settle.stamp_info.stamps_total == 0


@pytest.mark.asyncio
async def test_session_score_emits_stamp_end_screen() -> None:
    engine = WorldEngine(world_id="1", capacity=50)
    assert engine.games is not None
    session = memory_session("a", _player(1))
    await engine.rooms.join(session, 100)
    entered = await engine.games.enter(session, 904)
    assert not isinstance(entered, MatchError)
    assert entered.session.definition.rules_key == SoloGameRulesKey.ICE_FISHING.value

    session.outbound.clear()
    scored = await engine.games.score(session, 40)
    assert not isinstance(scored, MatchError)
    assert scored.coins == 4
    assert scored.packet.encode() == (
        GameOverPacket(
            room_id=904,
            coins=4,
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
        tuple(
            StampCatalogEntry(id=stamp_id, category_id=52, name=str(stamp_id))
            for stamp_id in ICE_FISHING_STAMP_IDS
        )
    )
    for stamp_id in ICE_FISHING_STAMP_IDS:
        await stamps.earn(1, stamp_id)

    engine = WorldEngine(world_id="1", capacity=50, stamps=stamps)
    assert engine.games is not None
    session = memory_session("a", _player(1))
    await engine.rooms.join(session, 100)
    await engine.games.enter(session, 904)
    session.outbound.clear()
    scored = await engine.games.score(session, 100)
    assert not isinstance(scored, MatchError)
    assert scored.coins == 20
    assert scored.packet.stamps_collected == 10
    assert scored.packet.stamps_total == 10
    assert scored.packet.total_stamps == 10


@pytest.mark.asyncio
@pytest.mark.parametrize("capability", [Capability.AS2, Capability.AS3])
async def test_ice_fishing_xt_join_score_leave_stamp_zo(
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
                args=(904,),
            ).encode()
        ),
        deps,
    )
    assert session.player is not None
    assert session.player.playing is True
    assert engine.rooms.room_of(1) is engine.rooms.get_by_ext(904)

    session.outbound.clear()
    await router.dispatch(
        ConnectionPhase.WORLD,
        decode_packet(
            DualXtPacket(
                category=XtCategory.WADDLE,
                handler=WaddleAction.GAME_OVER,
                room_id=-1,
                args=(40,),
            ).encode()
        ),
        deps,
    )
    expected = GameOverPacket(
        room_id=904,
        coins=4,
        recent_stamp_ids="",
        stamps_collected=0,
        stamps_total=10,
        total_stamps=0,
    )
    assert expected.encode() in session.outbound
    assert expected.encode() == "%xt%zo%904%4%%0%10%0%"
    assert engine.economy is not None
    assert await engine.economy.balance(1) == 4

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


def test_game_over_packet_stamp_form_for_ice_fishing() -> None:
    assert (
        GameOverPacket(
            room_id=904,
            coins=4,
            recent_stamp_ids="",
            stamps_collected=0,
            stamps_total=10,
            total_stamps=0,
        ).encode()
        == "%xt%zo%904%4%%0%10%0%"
    )
