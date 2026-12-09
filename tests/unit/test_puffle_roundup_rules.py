"""Puffle Round-Up score / rules / stamps surface — domain + AS2/AS3 XT."""

from __future__ import annotations

import pytest

from timesio.domain.games.puffle_roundup import (
    PUFFLE_ROUNDUP,
    PUFFLE_ROUNDUP_CLASSIC_FIELD_SIZE,
    PUFFLE_ROUNDUP_MAX_CLIENT_SCORE,
    PUFFLE_ROUNDUP_ROOM_EXT_ID,
    PUFFLE_ROUNDUP_ROUND_TICKS,
    PUFFLE_ROUNDUP_RULES,
    PuffleRoundUpRules,
    PuffleRoundupRunSummary,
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
    PuffleRoundupColor,
    PuffleRoundupStampKind,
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
    assert PUFFLE_ROUNDUP.room_ext_id == PUFFLE_ROUNDUP_ROOM_EXT_ID
    assert PUFFLE_ROUNDUP.rules_key == SoloGameRulesKey.PUFFLE_ROUNDUP.value
    assert PUFFLE_ROUNDUP.stamp_ids == ()
    assert PUFFLE_ROUNDUP_RULES.round_ticks == PUFFLE_ROUNDUP_ROUND_TICKS
    assert PUFFLE_ROUNDUP_RULES.classic_field_size == PUFFLE_ROUNDUP_CLASSIC_FIELD_SIZE


def test_classic_color_speed_sensitivity() -> None:
    rules = PUFFLE_ROUNDUP_RULES
    assert rules.speed_for(PuffleRoundupColor.WHITE) == 5
    assert rules.sensitivity_for(PuffleRoundupColor.WHITE) == 40
    assert rules.speed_for(PuffleRoundupColor.ORANGE) == 12
    assert rules.sensitivity_for(PuffleRoundupColor.ORANGE) == 110
    assert len(rules.color_stats) == 10


def test_puffles_wander_after_level_three() -> None:
    rules = PUFFLE_ROUNDUP_RULES
    assert rules.puffles_wander(3) is False
    assert rules.puffles_wander(4) is True
    with pytest.raises(ValueError):
        rules.puffles_wander(0)


def test_client_score_composition_wiki_formula() -> None:
    rules = PUFFLE_ROUNDUP_RULES
    # Full herd with 100 ticks left → score 1000 → 100 coins.
    score = rules.client_score_for_run(
        PuffleRoundupRunSummary(puffles_caught=10, seconds_remaining=100)
    )
    assert score == 1000
    assert rules.coins_for_score(score) == 100

    # Partial catch: 7 × 40 / 10 = 28 coins.
    partial = rules.client_score_for_run(
        PuffleRoundupRunSummary(puffles_caught=7, seconds_remaining=40)
    )
    assert partial == 280
    assert rules.coins_for_score(partial) == 28


def test_full_roundup_and_stamp_kinds() -> None:
    rules = PuffleRoundUpRules(
        stamp_kind_ids={
            PuffleRoundupStampKind.FULL_ROUNDUP: 832,
            PuffleRoundupStampKind.NICK_OF_TIME: 834,
            PuffleRoundupStampKind.ULTIMATE_HERDER: 836,
            PuffleRoundupStampKind.BACK_TO_THE_WILD: 831,
            PuffleRoundupStampKind.GOLD_RUSH: 838,
        }
    )
    full = PuffleRoundupRunSummary(
        puffles_caught=10,
        seconds_remaining=100,
        field_size=10,
    )
    kinds = rules.stamp_kinds_for_run(full)
    assert PuffleRoundupStampKind.FULL_ROUNDUP in kinds
    assert PuffleRoundupStampKind.NICK_OF_TIME not in kinds
    assert PuffleRoundupStampKind.ULTIMATE_HERDER not in kinds  # 100 coins < 145
    assert rules.stamp_ids_for_kinds(kinds) == (832,)

    nick = PuffleRoundupRunSummary(
        puffles_caught=10,
        seconds_remaining=4,
        field_size=10,
    )
    nick_kinds = rules.stamp_kinds_for_run(nick)
    assert PuffleRoundupStampKind.NICK_OF_TIME in nick_kinds
    assert rules.stamp_ids_for_kinds(nick_kinds) == (832, 834)

    with pytest.raises(MatchError):
        rules.client_score_for_run(
            PuffleRoundupRunSummary(puffles_caught=10, seconds_remaining=145)
        )

    # Classic max round coins is 120 (10×120); Ultimate Herder (145) needs a
    # remake-sized field. Session / playthrough / gold / fail streak kinds too.
    remake_ultimate = PuffleRoundupRunSummary(
        puffles_caught=15,
        seconds_remaining=100,
        field_size=15,
        monochrome_coins=120,
        session_coins=2500,
        playthrough_coins=500,
        gold_puffles_caught=3,
        fail_streak=3,
    )
    rich = rules.stamp_kinds_for_run(remake_ultimate)
    assert PuffleRoundupStampKind.ULTIMATE_HERDER in rich
    assert PuffleRoundupStampKind.MONOCHROME in rich
    assert PuffleRoundupStampKind.COIN_COLLECTOR in rich
    assert PuffleRoundupStampKind.PRO_HERDER in rich
    assert PuffleRoundupStampKind.GOLD_RUSH in rich
    assert PuffleRoundupStampKind.BACK_TO_THE_WILD in rich


def test_settle_empty_stamp_group_no_double() -> None:
    settle = PUFFLE_ROUNDUP_RULES.settle(280)
    assert settle.coins == 28
    assert settle.doubled is False
    assert settle.stamp_info.as_parts() == ("", 0, 0, 0)


def test_settle_all_stamps_doubles_coins() -> None:
    rules = PuffleRoundUpRules(stamp_ids=(14, 22))
    settle = rules.settle(
        1000,
        owned_stamp_ids=(14, 22, 99),
        recent_stamp_ids=(22,),
        total_stamps=3,
    )
    assert settle.coins == 200  # round(1000/10)=100 → ×2
    assert settle.doubled is True
    assert settle.stamp_info.recent_stamp_ids == "22"
    assert settle.stamp_info.stamps_collected == 2
    assert settle.stamp_info.stamps_total == 2
    assert settle.stamp_info.total_stamps == 3


def test_score_rejected_over_client_cap() -> None:
    with pytest.raises(MatchError) as exc:
        PUFFLE_ROUNDUP_RULES.coins_for_score(PUFFLE_ROUNDUP_MAX_CLIENT_SCORE + 1)
    assert exc.value.kind is MatchFailureKind.SCORE_REJECTED


@pytest.mark.asyncio
async def test_session_score_emits_stamp_end_screen() -> None:
    engine = WorldEngine(world_id="1", capacity=50)
    assert engine.games is not None
    session = memory_session("a", _player(1))
    await engine.rooms.join(session, 100)
    entered = await engine.games.enter(session, 902)
    assert not isinstance(entered, MatchError)
    assert entered.session.definition.rules_key == SoloGameRulesKey.PUFFLE_ROUNDUP.value

    session.outbound.clear()
    scored = await engine.games.score(session, 280)
    assert not isinstance(scored, MatchError)
    assert scored.coins == 28
    assert scored.packet.encode() == (
        GameOverPacket(
            room_id=902,
            coins=28,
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
    engine.games.register(PUFFLE_ROUNDUP.model_copy(update={"stamp_ids": (14, 22)}))
    session = memory_session("a", _player(1))
    await engine.rooms.join(session, 100)
    await engine.games.enter(session, 902)
    session.outbound.clear()
    scored = await engine.games.score(session, 1000)
    assert not isinstance(scored, MatchError)
    assert scored.coins == 200
    assert scored.packet.encode() == (
        GameOverPacket(
            room_id=902,
            coins=200,
            recent_stamp_ids="14|22",
            stamps_collected=2,
            stamps_total=2,
            total_stamps=2,
        ).encode()
    )


@pytest.mark.asyncio
@pytest.mark.parametrize("capability", [Capability.AS2, Capability.AS3])
async def test_puffle_roundup_xt_join_score_leave_stamp_zo(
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
                args=(902,),
            ).encode()
        ),
        deps,
    )
    assert session.player is not None
    assert session.player.playing is True
    assert engine.rooms.room_of(1) is engine.rooms.get_by_ext(902)

    session.outbound.clear()
    await router.dispatch(
        ConnectionPhase.WORLD,
        decode_packet(
            DualXtPacket(
                category=XtCategory.WADDLE,
                handler=WaddleAction.GAME_OVER,
                room_id=-1,
                args=(280,),
            ).encode()
        ),
        deps,
    )
    expected = GameOverPacket(
        room_id=902,
        coins=28,
        recent_stamp_ids="",
        stamps_collected=0,
        stamps_total=0,
        total_stamps=0,
    )
    assert expected.encode() in session.outbound
    # AS2/AS3 share the same ``zo`` stamp layout for this surface.
    assert expected.encode() == "%xt%zo%902%28%%0%0%0%"
    assert engine.economy is not None
    assert await engine.economy.balance(1) == 28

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


def test_game_over_packet_roundup_stamp_form() -> None:
    assert (
        GameOverPacket(
            room_id=902,
            coins=28,
            recent_stamp_ids="",
            stamps_collected=0,
            stamps_total=0,
            total_stamps=0,
        ).encode()
        == "%xt%zo%902%28%%0%0%0%"
    )
    assert (
        GameOverPacket(
            room_id=902,
            coins=200,
            recent_stamp_ids="14|22",
            stamps_collected=2,
            stamps_total=2,
            total_stamps=5,
        ).encode()
        == "%xt%zo%902%200%14|22%2%2%5%"
    )
