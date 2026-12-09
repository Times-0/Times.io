"""Card-Jitsu Water Sensei / Water mat XT stubs — AS2 + AS3."""

from __future__ import annotations

import pytest

from timesio.domain.match_rules.card_jitsu_water import (
    CARD_JITSU_WATER_ARENA_EXT_ID,
    DOJO_WATER_EXT_ID,
    WATER_MAT_WADDLE_IDS,
    WATER_SENSEI_ROOM_EXT_ID,
)
from timesio.domain.player import PlayerRuntime
from timesio.domain.session import memory_session
from timesio.domain.world import WorldEngine
from timesio.enums import Capability, ConnectionPhase, MatchRulesKey
from timesio.errors import MatchError
from timesio.protocol.codec import decode_packet
from timesio.protocol.handlers import build_world_router
from timesio.protocol.packets import StartCardJitsuWaterMatchPacket, StartCardMatchPacket
from timesio.protocol.router import HandlerDeps


def _player(pid: int, **kwargs: object) -> PlayerRuntime:
    kwargs.setdefault("nickname", f"p{pid}")
    kwargs.setdefault("color", pid)
    kwargs.setdefault("ninja_rank", pid)
    return PlayerRuntime(penguin_id=pid, **kwargs)  # type: ignore[arg-type]


@pytest.mark.parametrize("capability", [Capability.AS2, Capability.AS3])
async def test_water_sensei_jsen_emits_scard(capability: Capability) -> None:
    engine = WorldEngine(world_id="1", capacity=50)
    router = build_world_router()
    session = memory_session("s")
    session.player = _player(7, capability=capability, nickname="Hero", color=3)
    await engine.attach_session(session, session.player)
    session.phase = ConnectionPhase.WORLD
    await engine.rooms.join(session, WATER_SENSEI_ROOM_EXT_ID)
    deps = HandlerDeps().bind(session, engine)

    ok = await router.dispatch(
        ConnectionPhase.WORLD,
        decode_packet("%xt%z%jsen%-1%"),
        deps,
        session=session,
    )
    assert ok
    assert (
        StartCardMatchPacket(
            room_ext_id=CARD_JITSU_WATER_ARENA_EXT_ID,
            waddle_id=10_000,
            seat_count=1,
            tick=0,
            roster=("Hero|3",),
        ).encode()
        in session.outbound
    )
    assert engine.matches is not None
    mat = engine.matches.get(10_000)
    assert mat is not None
    assert mat.definition.rules_key == MatchRulesKey.CARD_JITSU_WATER.value
    assert mat.definition.arena_ext_id == CARD_JITSU_WATER_ARENA_EXT_ID


@pytest.mark.parametrize("capability", [Capability.AS2, Capability.AS3])
async def test_jsen_outside_sensei_rooms_is_silent(capability: Capability) -> None:
    engine = WorldEngine(world_id="1", capacity=50)
    router = build_world_router()
    session = memory_session("s")
    session.player = _player(1, capability=capability)
    await engine.attach_session(session, session.player)
    session.phase = ConnectionPhase.WORLD
    await engine.rooms.join(session, 100)
    session.outbound.clear()
    deps = HandlerDeps().bind(session, engine)

    ok = await router.dispatch(
        ConnectionPhase.WORLD,
        decode_packet("%xt%z%jsen%-1%"),
        deps,
        session=session,
    )
    assert ok
    assert not any(line.startswith("%xt%scard%") for line in session.outbound)


@pytest.mark.parametrize("capability", [Capability.AS2, Capability.AS3])
async def test_water_mat_fill_emits_cjms(capability: Capability) -> None:
    engine = WorldEngine(world_id="1", capacity=50)
    assert engine.matches is not None
    waddle_id = WATER_MAT_WADDLE_IDS[0]  # 410 → 2 seats
    a = memory_session("a", _player(1, capability=capability, color=1, ninja_rank=4))
    b = memory_session("b", _player(2, capability=capability, color=2, ninja_rank=0))
    await engine.attach_session(a, a.player)  # type: ignore[arg-type]
    await engine.attach_session(b, b.player)  # type: ignore[arg-type]
    await engine.rooms.join(a, DOJO_WATER_EXT_ID)
    await engine.rooms.join(b, DOJO_WATER_EXT_ID)

    a.outbound.clear()
    b.outbound.clear()
    first = await engine.matches.join_waddle(a, waddle_id)
    assert not isinstance(first, MatchError)
    assert first.started is False

    second = await engine.matches.join_waddle(b, waddle_id)
    assert not isinstance(second, MatchError)
    assert second.started is True

    expected = StartCardJitsuWaterMatchPacket(
        waddle_id=waddle_id,
        arena_ext_id=CARD_JITSU_WATER_ARENA_EXT_ID,
        stamp_room_ext_id=-CARD_JITSU_WATER_ARENA_EXT_ID,
        mode=2,
        colors=(1, 2),
        belts=(4, 0),
        penguin_ids=(1, 2),
    ).encode()
    assert expected in a.outbound
    assert expected in b.outbound
    mat = engine.matches.get(waddle_id)
    assert mat is not None
    assert mat.definition.rules_key == MatchRulesKey.CARD_JITSU_WATER.value
    assert a.player is not None and a.player.playing is True
    assert a.player.room_id == CARD_JITSU_WATER_ARENA_EXT_ID
