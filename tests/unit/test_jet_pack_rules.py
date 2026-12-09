"""Jet Pack Adventure score / rules / stamps surface — domain + AS2/AS3 XT."""

from __future__ import annotations

import pytest

from timesio.domain.games.jet_pack import (
    JET_PACK,
    JET_PACK_ACE_PILOT_BONUS_COINS,
    JET_PACK_FUEL_CANS_PER_LEVEL,
    JET_PACK_KERCHING_COINS,
    JET_PACK_ONE_UP_TOTAL,
    JET_PACK_ROOM_EXT_ID,
    JET_PACK_RULES,
    JET_PACK_STAMP_GROUP_ID,
    JET_PACK_STAMP_IDS,
    JET_PACK_TOTAL_FUEL_CANS,
    JetPackRules,
    JetPackRunSummary,
)
from timesio.domain.player import PlayerRuntime
from timesio.domain.session import memory_session
from timesio.domain.stamp import MemoryStampStore, StampCatalogEntry, StampService
from timesio.domain.world import WorldEngine
from timesio.enums import (
    Capability,
    ConnectionPhase,
    JetPackCollectable,
    JetPackStampKind,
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
    assert JET_PACK.room_ext_id == JET_PACK_ROOM_EXT_ID
    assert JET_PACK.rules_key == SoloGameRulesKey.JET_PACK.value
    assert JET_PACK.score_mode.value == "divide_by_ten"
    assert JET_PACK.stamp_ids == JET_PACK_STAMP_IDS
    assert len(JET_PACK.stamp_ids) == 18
    assert JET_PACK_RULES.stamp_group_id == JET_PACK_STAMP_GROUP_ID
    assert JET_PACK_TOTAL_FUEL_CANS == 26
    assert JET_PACK_FUEL_CANS_PER_LEVEL == (5, 4, 5, 8, 4)
    assert JET_PACK_RULES.coins_for_collectable(JetPackCollectable.COIN_10) == 10
    assert JET_PACK_RULES.coins_for_collectable(JetPackCollectable.FUEL) == 0


def test_fuel_bonus_and_wiki_coins_encoding() -> None:
    rules = JET_PACK_RULES
    assert rules.fuel_bonus_for_fraction(1.0) == 50
    assert rules.fuel_bonus_for_fraction(0.0) == 0
    assert rules.fuel_bonus_for_fraction(0.5) == 25

    run = JetPackRunSummary(
        levels_completed=2,
        coin_ones=5,
        coin_tens=3,
        fuel_remaining_by_level=(1.0, 0.5),
    )
    # 5 + 30 + 50 + 25 = 110 wiki coins → client score 1100.
    assert rules.wiki_coins_for_run(run) == 110
    assert rules.client_score_for_run(run) == 1100
    assert rules.coins_for_score(1100) == 110


def test_ace_pilot_bonus_and_kerching() -> None:
    rules = JET_PACK_RULES
    ace = JetPackRunSummary(
        levels_completed=5,
        coin_ones=0,
        coin_tens=0,
        fuel_remaining_by_level=(0.0, 0.0, 0.0, 0.0, 0.0),
    )
    assert rules.is_ace_pilot_run(ace)
    assert rules.wiki_coins_for_run(ace) == JET_PACK_ACE_PILOT_BONUS_COINS
    kinds = rules.stamp_kinds_for_run(ace)
    assert JetPackStampKind.ACE_PILOT in kinds
    assert JetPackStampKind.JET_PACK_5 in kinds
    assert JetPackStampKind.KERCHING in kinds  # 1000 ≥ 650
    assert rules.client_score_for_run(ace) == JET_PACK_ACE_PILOT_BONUS_COINS * 10

    with_puffle = JetPackRunSummary(
        levels_completed=5,
        green_puffle=True,
        fuel_remaining_by_level=(0.0,) * 5,
    )
    assert not rules.is_ace_pilot_run(with_puffle)
    assert JetPackStampKind.ACE_PILOT not in rules.stamp_kinds_for_run(with_puffle)
    assert JetPackStampKind.PUFFLE_PILOT in rules.stamp_kinds_for_run(with_puffle)


def test_stamp_kinds_fuel_ranks_one_ups_and_puffle() -> None:
    kinds = JET_PACK_RULES.stamp_kinds_for_run(
        JetPackRunSummary(
            levels_completed=5,
            coin_ones=0,
            coin_tens=70,  # 700 coins
            fuel_cans_by_level=JET_PACK_FUEL_CANS_PER_LEVEL,
            one_ups=JET_PACK_ONE_UP_TOTAL,
            fuel_remaining_by_level=(1.0,) * 5,  # +250 fuel bonus → 950 total
            returned_to_launch_pad=True,
            crash_landed_forest=True,
            fuel_while_falling=True,
            green_puffle=True,
            puffle_coins=450,
            puffle_boost=True,
        )
    )
    assert JetPackStampKind.LIFT_OFF in kinds
    assert JetPackStampKind.FUEL_RANK_1 in kinds
    assert JetPackStampKind.FUEL_RANK_5 in kinds
    assert JetPackStampKind.FUEL_COMMAND in kinds
    assert JetPackStampKind.JET_PACK_5 in kinds
    assert JetPackStampKind.CRASH in kinds
    assert JetPackStampKind.ONE_UP_LEADER in kinds
    assert JetPackStampKind.ONE_UP_CAPTAIN in kinds
    assert JetPackStampKind.FUEL_WINGS in kinds
    assert JetPackStampKind.KERCHING in kinds
    assert JetPackStampKind.PUFFLE_PILOT in kinds
    assert JetPackStampKind.PUFFLE_BONUS in kinds
    assert JetPackStampKind.PUFFLE_PLUS in kinds
    assert JetPackStampKind.PUFFLE_BOOST in kinds
    assert JetPackStampKind.ACE_PILOT not in kinds
    ids = JET_PACK_RULES.stamp_ids_for_kinds(kinds)
    assert 37 in ids and 47 in ids and 46 in ids and 205 in ids
    assert JET_PACK_RULES.wiki_coins_for_run(
        JetPackRunSummary(
            levels_completed=5,
            coin_tens=70,
            fuel_remaining_by_level=(1.0,) * 5,
        )
    ) >= JET_PACK_KERCHING_COINS


def test_settle_bound_stamp_group_no_double_without_ownership() -> None:
    settle = JET_PACK_RULES.settle(80)
    assert settle.coins == 8
    assert settle.doubled is False
    assert settle.stamp_info.as_parts() == ("", 0, 18, 0)


def test_settle_all_stamps_doubles_coins() -> None:
    rules = JetPackRules(stamp_ids=(37, 38))
    settle = rules.settle(
        100,
        owned_stamp_ids=(37, 38, 99),
        recent_stamp_ids=(38,),
        total_stamps=3,
    )
    assert settle.coins == 20  # round(100/10)=10 → ×2
    assert settle.doubled is True
    assert settle.stamp_info.recent_stamp_ids == "38"
    assert settle.stamp_info.stamps_collected == 2
    assert settle.stamp_info.stamps_total == 2
    assert settle.stamp_info.total_stamps == 3


def test_score_rejected_over_client_cap() -> None:
    with pytest.raises(MatchError) as exc:
        JET_PACK_RULES.coins_for_score(JET_PACK_RULES.max_client_score + 1)
    assert exc.value.kind is MatchFailureKind.SCORE_REJECTED


@pytest.mark.asyncio
async def test_session_score_emits_stamp_end_screen() -> None:
    engine = WorldEngine(world_id="1", capacity=50)
    assert engine.games is not None
    session = memory_session("a", _player(1))
    await engine.rooms.join(session, 100)
    entered = await engine.games.enter(session, 906)
    assert not isinstance(entered, MatchError)
    assert entered.session.definition.rules_key == SoloGameRulesKey.JET_PACK.value
    assert entered.session.definition.stamp_ids == JET_PACK_STAMP_IDS

    session.outbound.clear()
    scored = await engine.games.score(session, 80)
    assert not isinstance(scored, MatchError)
    assert scored.coins == 8
    assert scored.packet.encode() == (
        GameOverPacket(
            room_id=906,
            coins=8,
            recent_stamp_ids="",
            stamps_collected=0,
            stamps_total=18,
            total_stamps=0,
        ).encode()
    )


@pytest.mark.asyncio
async def test_session_score_doubles_when_stamp_group_complete() -> None:
    stamps = StampService(store=MemoryStampStore())
    stamps.bind_catalog(
        (
            StampCatalogEntry(id=37, category_id=11, name="Lift Off!"),
            StampCatalogEntry(id=38, category_id=11, name="Fuel Rank 1"),
        )
    )
    await stamps.earn(1, 37)
    await stamps.earn(1, 38)

    engine = WorldEngine(world_id="1", capacity=50, stamps=stamps)
    assert engine.games is not None
    engine.games.register(JET_PACK.model_copy(update={"stamp_ids": (37, 38)}))
    session = memory_session("a", _player(1))
    await engine.rooms.join(session, 100)
    await engine.games.enter(session, 906)
    session.outbound.clear()
    scored = await engine.games.score(session, 100)
    assert not isinstance(scored, MatchError)
    assert scored.coins == 20
    assert scored.packet.encode() == (
        GameOverPacket(
            room_id=906,
            coins=20,
            recent_stamp_ids="37|38",
            stamps_collected=2,
            stamps_total=2,
            total_stamps=2,
        ).encode()
    )


@pytest.mark.asyncio
@pytest.mark.parametrize("capability", [Capability.AS2, Capability.AS3])
async def test_jet_pack_xt_join_score_leave_stamp_zo(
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
                args=(906,),
            ).encode()
        ),
        deps,
    )
    assert session.player is not None
    assert session.player.playing is True
    assert engine.rooms.room_of(1) is engine.rooms.get_by_ext(906)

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
        room_id=906,
        coins=8,
        recent_stamp_ids="",
        stamps_collected=0,
        stamps_total=18,
        total_stamps=0,
    )
    assert expected.encode() in session.outbound
    assert expected.encode() == "%xt%zo%906%8%%0%18%0%"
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


def test_game_over_packet_stamp_form_for_jet_pack() -> None:
    assert (
        GameOverPacket(
            room_id=906,
            coins=8,
            recent_stamp_ids="",
            stamps_collected=0,
            stamps_total=18,
            total_stamps=0,
        ).encode()
        == "%xt%zo%906%8%%0%18%0%"
    )
