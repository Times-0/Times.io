"""Cart Surfer score / rules / stamps surface — domain + AS2/AS3 XT."""

from __future__ import annotations

import pytest

from timesio.domain.games.cart_surfer import (
    CART_SURFER,
    CART_SURFER_CART_MASTER_COINS,
    CART_SURFER_CART_PRO_COINS,
    CART_SURFER_ROOM_EXT_ID,
    CART_SURFER_RULES,
    CART_SURFER_STAMP_GROUP_ID,
    CART_SURFER_STAMP_IDS,
    CART_SURFER_TRICK_MASTER_COUNT,
    CART_SURFER_TRICK_POINTS,
    CartSurferRules,
    CartSurferRunSummary,
    CartSurferTrickEvent,
)
from timesio.domain.player import PlayerRuntime
from timesio.domain.session import memory_session
from timesio.domain.stamp import MemoryStampStore, StampCatalogEntry, StampService
from timesio.domain.world import WorldEngine
from timesio.enums import (
    Capability,
    CartSurferStampKind,
    CartSurferTrick,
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
    assert CART_SURFER.room_ext_id == CART_SURFER_ROOM_EXT_ID
    assert CART_SURFER.rules_key == SoloGameRulesKey.CART_SURFER.value
    assert CART_SURFER.score_mode.value == "divide_by_ten"
    assert CART_SURFER.stamp_ids == CART_SURFER_STAMP_IDS
    assert len(CART_SURFER.stamp_ids) == 12
    assert CART_SURFER_RULES.stamp_group_id == CART_SURFER_STAMP_GROUP_ID
    assert CART_SURFER_TRICK_POINTS[CartSurferTrick.FLIP] == 100
    assert CART_SURFER_TRICK_POINTS[CartSurferTrick.SPIN_LEFT] == 80


def test_trick_points_repeat_halving_and_grind_exempt() -> None:
    rules = CART_SURFER_RULES
    flip = CartSurferTrickEvent(CartSurferTrick.FLIP)
    spin = CartSurferTrickEvent(CartSurferTrick.SPIN_LEFT)
    grind = CartSurferTrickEvent(CartSurferTrick.CART_GRIND_LEFT, hold_bonus=40)

    assert rules.points_for_events((flip, spin)) == 100 + 80
    assert rules.points_for_events((flip, flip)) == 100 + 50
    assert rules.points_for_events((grind, grind)) == (20 + 40) + (20 + 40)
    crashed = CartSurferTrickEvent(CartSurferTrick.FLIP, crashed=True)
    assert rules.points_for_events((flip, crashed, flip)) == 100 + 100


def test_client_score_points_then_divide_by_ten_coins() -> None:
    rules = CART_SURFER_RULES
    run = CartSurferRunSummary(
        tricks=(
            CartSurferTrickEvent(CartSurferTrick.FLIP),
            CartSurferTrickEvent(CartSurferTrick.SPIN_RIGHT),
        )
    )
    # Flip + Spin = 180 points → Timeline round(180/10) = 18 coins.
    assert rules.client_score_for_run(run) == 180
    assert rules.coins_for_score(180) == 18
    assert rules.coins_for_score(CART_SURFER_CART_PRO_COINS * 10) == 150


def test_stamp_kinds_for_run_wiki_and_trick_master() -> None:
    master_events = tuple(
        CartSurferTrickEvent(trick)
        for trick in CartSurferTrick
        if trick is not CartSurferTrick.JUMP
    )
    assert len(master_events) == CART_SURFER_TRICK_MASTER_COUNT

    kinds = CART_SURFER_RULES.stamp_kinds_for_run(
        CartSurferRunSummary(
            tricks=master_events
            + tuple(CartSurferTrickEvent(CartSurferTrick.FLIP) for _ in range(9))
            + tuple(CartSurferTrickEvent(CartSurferTrick.HANDSTAND) for _ in range(9)),
            settle_score=CART_SURFER_CART_MASTER_COINS * 10,
            recovered_wobble=True,
            recovered_wobble_with_puffle=True,
            grind_corners=8,
            surf_corners=8,
            flip_streak=20,
            tricks_with_puffle=20,
        )
    )
    assert CartSurferStampKind.TRICK_MASTER in kinds
    assert CartSurferStampKind.GREAT_BALANCE in kinds
    assert CartSurferStampKind.CART_PRO in kinds
    assert CartSurferStampKind.CART_EXPERT in kinds
    assert CartSurferStampKind.CART_MASTER in kinds
    assert CartSurferStampKind.MINE_MARVEL in kinds
    assert CartSurferStampKind.MINE_MISSION in kinds
    assert CartSurferStampKind.PUFFLE_POWER in kinds
    assert CartSurferStampKind.MINE_GRIND in kinds
    assert CartSurferStampKind.SURFS_UP in kinds
    assert CartSurferStampKind.FLIP_MANIA in kinds
    assert CartSurferStampKind.ULTIMATE_DUO in kinds
    ids = CART_SURFER_RULES.stamp_ids_for_kinds(kinds)
    assert 218 in ids and 206 in ids and 210 in ids


def test_settle_bound_stamp_group_no_double_without_ownership() -> None:
    settle = CART_SURFER_RULES.settle(80)
    assert settle.coins == 8
    assert settle.doubled is False
    assert settle.stamp_info.as_parts() == ("", 0, 12, 0)


def test_settle_all_stamps_doubles_coins() -> None:
    rules = CartSurferRules(stamp_ids=(206, 212))
    settle = rules.settle(
        100,
        owned_stamp_ids=(206, 212, 99),
        recent_stamp_ids=(212,),
        total_stamps=3,
    )
    assert settle.coins == 20  # round(100/10)=10 → ×2
    assert settle.doubled is True
    assert settle.stamp_info.recent_stamp_ids == "212"
    assert settle.stamp_info.stamps_collected == 2
    assert settle.stamp_info.stamps_total == 2
    assert settle.stamp_info.total_stamps == 3


def test_score_rejected_over_client_cap() -> None:
    with pytest.raises(MatchError) as exc:
        CART_SURFER_RULES.coins_for_score(CART_SURFER_RULES.max_client_score + 1)
    assert exc.value.kind is MatchFailureKind.SCORE_REJECTED


@pytest.mark.asyncio
async def test_session_score_emits_stamp_end_screen() -> None:
    engine = WorldEngine(world_id="1", capacity=50)
    assert engine.games is not None
    session = memory_session("a", _player(1))
    await engine.rooms.join(session, 100)
    entered = await engine.games.enter(session, 905)
    assert not isinstance(entered, MatchError)
    assert entered.session.definition.rules_key == SoloGameRulesKey.CART_SURFER.value
    assert entered.session.definition.stamp_ids == CART_SURFER_STAMP_IDS

    session.outbound.clear()
    scored = await engine.games.score(session, 80)
    assert not isinstance(scored, MatchError)
    assert scored.coins == 8
    assert scored.packet.encode() == (
        GameOverPacket(
            room_id=905,
            coins=8,
            recent_stamp_ids="",
            stamps_collected=0,
            stamps_total=12,
            total_stamps=0,
        ).encode()
    )


@pytest.mark.asyncio
async def test_session_score_doubles_when_stamp_group_complete() -> None:
    stamps = StampService(store=MemoryStampStore())
    stamps.bind_catalog(
        (
            StampCatalogEntry(id=206, category_id=28, name="Cart Pro"),
            StampCatalogEntry(id=212, category_id=28, name="Great Balance"),
        )
    )
    await stamps.earn(1, 206)
    await stamps.earn(1, 212)

    engine = WorldEngine(world_id="1", capacity=50, stamps=stamps)
    assert engine.games is not None
    engine.games.register(CART_SURFER.model_copy(update={"stamp_ids": (206, 212)}))
    session = memory_session("a", _player(1))
    await engine.rooms.join(session, 100)
    await engine.games.enter(session, 905)
    session.outbound.clear()
    scored = await engine.games.score(session, 100)
    assert not isinstance(scored, MatchError)
    assert scored.coins == 20
    assert scored.packet.encode() == (
        GameOverPacket(
            room_id=905,
            coins=20,
            recent_stamp_ids="206|212",
            stamps_collected=2,
            stamps_total=2,
            total_stamps=2,
        ).encode()
    )


@pytest.mark.asyncio
@pytest.mark.parametrize("capability", [Capability.AS2, Capability.AS3])
async def test_cart_surfer_xt_join_score_leave_stamp_zo(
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
                args=(905,),
            ).encode()
        ),
        deps,
    )
    assert session.player is not None
    assert session.player.playing is True
    assert engine.rooms.room_of(1) is engine.rooms.get_by_ext(905)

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
        room_id=905,
        coins=8,
        recent_stamp_ids="",
        stamps_collected=0,
        stamps_total=12,
        total_stamps=0,
    )
    assert expected.encode() in session.outbound
    assert expected.encode() == "%xt%zo%905%8%%0%12%0%"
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


def test_game_over_packet_stamp_form_for_cart_surfer() -> None:
    assert (
        GameOverPacket(
            room_id=905,
            coins=8,
            recent_stamp_ids="",
            stamps_collected=0,
            stamps_total=12,
            total_stamps=0,
        ).encode()
        == "%xt%zo%905%8%%0%12%0%"
    )
