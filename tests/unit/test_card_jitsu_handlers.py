"""Card-Jitsu mat XT stubs (`z#jmm` / `lmm` / `jsen` / `gwcj`) — AS2 + AS3."""

from __future__ import annotations

import pytest

from timesio.domain.card_jitsu import (
    CARD_JITSU_ARENA_EXT_ID,
    CARD_JITSU_MAT_WADDLE_MAX,
    CARD_JITSU_MAT_WADDLE_MIN,
    SENSEI_ROOM_EXT_ID,
)
from timesio.domain.player import PlayerRuntime
from timesio.domain.session import memory_session
from timesio.domain.world import WorldEngine
from timesio.enums import (
    Capability,
    ConnectionPhase,
    MatchRulesKey,
    WaddleAction,
    XtCategory,
    xt_action_key,
)
from timesio.protocol.codec import decode_packet
from timesio.protocol.handlers import GetCardJitsuMatBody, build_world_router
from timesio.protocol.handlers.waddle import SendMoveBody
from timesio.protocol.packets import (
    JoinCardMatchmakingPacket,
    StartCardMatchPacket,
    TickCardMatchmakingPacket,
)
from timesio.protocol.router import HandlerDeps, body_from_packet


def _player(pid: int, **kwargs: object) -> PlayerRuntime:
    kwargs.setdefault("nickname", f"p{pid}")
    kwargs.setdefault("color", pid)
    return PlayerRuntime(penguin_id=pid, **kwargs)  # type: ignore[arg-type]


def _engine() -> WorldEngine:
    return WorldEngine(world_id="1", capacity=50)


@pytest.mark.parametrize("capability", [Capability.AS2, Capability.AS3])
async def test_card_jitsu_action_keys_and_matchmaking(capability: Capability) -> None:
    assert xt_action_key(XtCategory.WADDLE, WaddleAction.JOIN_CARD_MATCHMAKING) == "z#jmm"
    assert xt_action_key(XtCategory.WADDLE, WaddleAction.LEAVE_CARD_MATCHMAKING) == "z#lmm"
    assert xt_action_key(XtCategory.WADDLE, WaddleAction.JOIN_SENSEI_MATCH) == "z#jsen"
    assert xt_action_key(XtCategory.WADDLE, WaddleAction.GET_CARD_JITSU_MAT) == "z#gwcj"

    engine = _engine()
    router = build_world_router()

    s1 = memory_session("a")
    s1.player = _player(1, capability=capability)
    await engine.attach_session(s1, s1.player)
    s1.phase = ConnectionPhase.WORLD
    await engine.rooms.join(s1, 951)
    deps1 = HandlerDeps().bind(s1, engine)

    ok = await router.dispatch(
        ConnectionPhase.WORLD,
        decode_packet("%xt%z%jmm%-1%"),
        deps1,
        session=s1,
    )
    assert ok
    assert JoinCardMatchmakingPacket(nickname="p1").encode() in s1.outbound
    assert any(line.startswith("%xt%tmm%") for line in s1.outbound)

    s2 = memory_session("b")
    s2.player = _player(2, capability=capability)
    await engine.attach_session(s2, s2.player)
    s2.phase = ConnectionPhase.WORLD
    await engine.rooms.join(s2, 951)
    deps2 = HandlerDeps().bind(s2, engine)
    ok = await router.dispatch(
        ConnectionPhase.WORLD,
        decode_packet("%xt%z%jmm%-1%"),
        deps2,
        session=s2,
    )
    assert ok

    assert any(line.startswith("%xt%scard%") for line in s1.outbound)
    assert any(line.startswith("%xt%scard%") for line in s2.outbound)

    ok = await router.dispatch(
        ConnectionPhase.WORLD,
        decode_packet("%xt%z%lmm%-1%"),
        deps1,
        session=s1,
    )
    assert ok


@pytest.mark.parametrize("capability", [Capability.AS2, Capability.AS3])
async def test_join_sensei_and_igloo_mat(capability: Capability) -> None:
    engine = _engine()
    router = build_world_router()

    session = memory_session("s")
    session.player = _player(7, capability=capability, nickname="Hero")
    await engine.attach_session(session, session.player)
    session.phase = ConnectionPhase.WORLD
    await engine.rooms.join(session, SENSEI_ROOM_EXT_ID)
    deps = HandlerDeps().bind(session, engine)

    ok = await router.dispatch(
        ConnectionPhase.WORLD,
        decode_packet("%xt%z%jsen%-1%"),
        deps,
        session=session,
    )
    assert ok
    assert StartCardMatchPacket(
        room_ext_id=CARD_JITSU_ARENA_EXT_ID,
        waddle_id=10_000,
        seat_count=1,
        tick=0,
        roster=("Hero|7",),
    ).encode() in session.outbound
    assert engine.matches is not None
    classic_mat = engine.matches.get(10_000)
    assert classic_mat is not None
    assert classic_mat.definition.rules_key == MatchRulesKey.CARD_JITSU.value

    await engine.rooms.join(session, 100)
    body = body_from_packet(GetCardJitsuMatBody, decode_packet("%xt%z%gwcj%-1%250%"))
    assert isinstance(body, GetCardJitsuMatBody)
    assert body.waddle_id == 250
    ok = await router.dispatch(
        ConnectionPhase.WORLD,
        decode_packet("%xt%z%gwcj%-1%250%"),
        deps,
        session=session,
    )
    assert ok
    assert engine.matches is not None
    mat = engine.matches.get(250)
    assert mat is not None
    assert mat.definition.rules_key == MatchRulesKey.CARD_JITSU.value
    assert mat.definition.room_ext_id == 100

    ok = await router.dispatch(
        ConnectionPhase.WORLD,
        decode_packet("%xt%z%gwcj%-1%1%"),
        deps,
        session=session,
    )
    assert ok
    assert engine.matches.get(CARD_JITSU_MAT_WADDLE_MIN) is not None
    ok = await router.dispatch(
        ConnectionPhase.WORLD,
        decode_packet("%xt%z%gwcj%-1%999%"),
        deps,
        session=session,
    )
    assert ok
    assert engine.matches.get(CARD_JITSU_MAT_WADDLE_MAX) is not None


def test_send_move_body_joins_card_jitsu_args() -> None:
    packet = decode_packet("%xt%z%zm%-1%pick%11%")
    body = body_from_packet(SendMoveBody, packet)
    assert isinstance(body, SendMoveBody)
    assert body.move == "pick"
    tokens = [str(arg) for arg in packet.args]
    assert "|".join(tokens) == "pick|11"


def test_card_jitsu_packets_encode() -> None:
    assert JoinCardMatchmakingPacket(nickname="A").encode() == "%xt%jmm%A%"
    assert TickCardMatchmakingPacket(tick=3, nicknames=("A", "B")).encode() == (
        "%xt%tmm%3%A%B%"
    )
    assert StartCardMatchPacket(
        room_ext_id=998,
        waddle_id=12,
        seat_count=2,
        tick=1,
        roster=("A|1", "B|2"),
    ).encode() == "%xt%scard%998%12%2%1%A|1%B|2%"
