"""Card-Jitsu Water mat → arena → ``z#zm`` board loop (AS2 + AS3)."""

from __future__ import annotations

import pytest

from timesio.domain.match_rules.card_jitsu_water import (
    CARD_JITSU_WATER_ARENA_EXT_ID,
    DOJO_WATER_EXT_ID,
    WATER_MAT_WADDLE_IDS,
)
from timesio.domain.player import PlayerRuntime
from timesio.domain.session import memory_session
from timesio.domain.world import WorldEngine
from timesio.enums import Capability, ConnectionPhase, MatchPhase, MatchRulesKey
from timesio.errors import MatchError
from timesio.protocol.codec import decode_packet
from timesio.protocol.handlers import build_world_router
from timesio.protocol.packets import (
    CardJitsuWaterGameMovePacket,
    StartCardJitsuWaterMatchPacket,
)
from timesio.protocol.router import HandlerDeps

WATER_MAT = WATER_MAT_WADDLE_IDS[0]


def _player(pid: int, **kwargs: object) -> PlayerRuntime:
    kwargs.setdefault("nickname", f"p{pid}")
    kwargs.setdefault("color", pid)
    kwargs.setdefault("ninja_rank", pid)
    return PlayerRuntime(penguin_id=pid, **kwargs)  # type: ignore[arg-type]


def test_water_game_move_packet_encode_as2_as3_same() -> None:
    """Water ``zm`` body is capability-blind (``&``-joined; no AS2/AS3 layout fork)."""
    pkt = CardJitsuWaterGameMovePacket(tokens=("pt", 0, "1-22", "22-3-0"))
    assert pkt.encode() == "%xt%zm%pt&0&1-22&22-3-0%"
    assert (
        CardJitsuWaterGameMovePacket(tokens=("bi", 5, "10-3-0")).encode()
        == "%xt%zm%bi&5&10-3-0%"
    )
    assert CardJitsuWaterGameMovePacket(tokens=("pm", "0-21")).encode() == "%xt%zm%pm&0-21%"


@pytest.mark.asyncio
@pytest.mark.parametrize("capability", [Capability.AS2, Capability.AS3])
async def test_water_mat_fill_bootstraps_board_and_ready_zm(capability: Capability) -> None:
    engine = WorldEngine(world_id="1", capacity=50)
    assert engine.matches is not None
    a = memory_session("a", _player(1, capability=capability, color=1, ninja_rank=4))
    b = memory_session("b", _player(2, capability=capability, color=2, ninja_rank=0))
    await engine.attach_session(a, a.player)  # type: ignore[arg-type]
    await engine.attach_session(b, b.player)  # type: ignore[arg-type]
    await engine.rooms.join(a, DOJO_WATER_EXT_ID)
    await engine.rooms.join(b, DOJO_WATER_EXT_ID)
    a.phase = ConnectionPhase.WORLD
    b.phase = ConnectionPhase.WORLD
    router = build_world_router()

    a.outbound.clear()
    b.outbound.clear()
    first = await engine.matches.join_waddle(a, WATER_MAT)
    assert not isinstance(first, MatchError)
    second = await engine.matches.join_waddle(b, WATER_MAT)
    assert not isinstance(second, MatchError)
    assert second.started is True

    match = engine.matches.get(WATER_MAT)
    assert match is not None
    assert match.definition.rules_key == MatchRulesKey.CARD_JITSU_WATER.value
    assert match.phase is MatchPhase.ACTIVE
    assert a.player is not None and a.player.room_id == CARD_JITSU_WATER_ARENA_EXT_ID

    expected_cjms = StartCardJitsuWaterMatchPacket(
        waddle_id=WATER_MAT,
        arena_ext_id=CARD_JITSU_WATER_ARENA_EXT_ID,
        stamp_room_ext_id=-CARD_JITSU_WATER_ARENA_EXT_ID,
        mode=2,
        colors=(1, 2),
        belts=(4, 0),
        penguin_ids=(1, 2),
    ).encode()
    assert expected_cjms in a.outbound
    assert any(line.startswith("%xt%zm%") and "bi&" in line for line in a.outbound)
    assert any(line.startswith("%xt%zm%") and "po&0" in line for line in a.outbound)
    assert any(line.startswith("%xt%zm%") and "ci&" in line for line in a.outbound)

    a.outbound.clear()
    b.outbound.clear()
    await router.dispatch(
        ConnectionPhase.WORLD,
        decode_packet("%xt%z%zm%-1%103%"),
        HandlerDeps().bind(a, engine),
        session=a,
    )
    await router.dispatch(
        ConnectionPhase.WORLD,
        decode_packet("%xt%z%zm%-1%103%"),
        HandlerDeps().bind(b, engine),
        session=b,
    )
    assert match.state["phase"] == "playing"
    assert any(line.startswith("%xt%zm%") and "tt&" in line for line in a.outbound)
    assert any(line.startswith("%xt%zm%") and "pi&" in line for line in a.outbound)


@pytest.mark.asyncio
@pytest.mark.parametrize("capability", [Capability.AS2, Capability.AS3])
async def test_water_select_card_unicast_cp(capability: Capability) -> None:
    engine = WorldEngine(world_id="1", capacity=50)
    assert engine.matches is not None
    a = memory_session("a", _player(11, capability=capability))
    b = memory_session("b", _player(12, capability=capability))
    await engine.attach_session(a, a.player)  # type: ignore[arg-type]
    await engine.attach_session(b, b.player)  # type: ignore[arg-type]
    await engine.rooms.join(a, DOJO_WATER_EXT_ID)
    await engine.rooms.join(b, DOJO_WATER_EXT_ID)
    a.phase = ConnectionPhase.WORLD
    b.phase = ConnectionPhase.WORLD
    router = build_world_router()

    await engine.matches.join_waddle(a, WATER_MAT)
    await engine.matches.join_waddle(b, WATER_MAT)
    match = engine.matches.get(WATER_MAT)
    assert match is not None

    await router.dispatch(
        ConnectionPhase.WORLD,
        decode_packet("%xt%z%zm%-1%103%"),
        HandlerDeps().bind(a, engine),
        session=a,
    )
    await router.dispatch(
        ConnectionPhase.WORLD,
        decode_packet("%xt%z%zm%-1%103%"),
        HandlerDeps().bind(b, engine),
        session=b,
    )

    hand = match.state["hands"]["0"]
    assert isinstance(hand, list) and isinstance(hand[0], dict)
    hand_id = hand[0]["hand_id"]
    a.outbound.clear()
    b.outbound.clear()
    await router.dispatch(
        ConnectionPhase.WORLD,
        decode_packet(f"%xt%z%zm%-1%110%{hand_id}%"),
        HandlerDeps().bind(a, engine),
        session=a,
    )
    assert any(line.startswith("%xt%zm%") and "cp&" in line for line in a.outbound)
    assert not any(line.startswith("%xt%zm%") and "cp&" in line for line in b.outbound)
