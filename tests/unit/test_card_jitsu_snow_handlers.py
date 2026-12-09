"""Card-Jitsu Snow entry XT stubs — AS2 + AS3."""

from __future__ import annotations

import pytest

from timesio.domain.card_jitsu_snow import (
    CARD_JITSU_SNOW_GAME_EXT_ID,
    CARD_JITSU_SNOW_SESSION_MODE,
    SNOW_DOJO_EXT_ID,
)
from timesio.domain.player import PlayerRuntime
from timesio.domain.session import memory_session
from timesio.domain.world import WorldEngine
from timesio.enums import Capability, ConnectionPhase
from timesio.protocol.codec import decode_packet
from timesio.protocol.handlers import build_world_router
from timesio.protocol.packets import MultiplayerSessionKeyPacket
from timesio.protocol.router import HandlerDeps


def _player(pid: int, **kwargs: object) -> PlayerRuntime:
    kwargs.setdefault("nickname", f"p{pid}")
    kwargs.setdefault("color", pid)
    return PlayerRuntime(penguin_id=pid, **kwargs)  # type: ignore[arg-type]


def _mpsk_lines(outbound: list[str]) -> list[str]:
    return [line for line in outbound if line.startswith("%xt%mpsk%")]


@pytest.mark.parametrize("capability", [Capability.AS2, Capability.AS3])
async def test_join_snow_game_emits_mpsk(capability: Capability) -> None:
    engine = WorldEngine(world_id="1", capacity=50)
    router = build_world_router()
    session = memory_session("s")
    session.player = _player(7, capability=capability)
    await engine.attach_session(session, session.player)
    session.phase = ConnectionPhase.WORLD
    await engine.rooms.join(session, SNOW_DOJO_EXT_ID)
    session.outbound.clear()
    deps = HandlerDeps().bind(session, engine)

    ok = await router.dispatch(
        ConnectionPhase.WORLD,
        decode_packet(f"%xt%j%jr%-1%0%0%{CARD_JITSU_SNOW_GAME_EXT_ID}%"),
        deps,
        session=session,
    )
    assert ok
    mpsk = _mpsk_lines(session.outbound)
    assert len(mpsk) == 1
    # Token is opaque; assert Timeline-shaped frame + mode.
    decoded = decode_packet(mpsk[0])
    assert decoded.handler == "mpsk" or decoded.action == "mpsk"
    assert mpsk[0].endswith(f"%{CARD_JITSU_SNOW_SESSION_MODE}%")
    assert f"%{CARD_JITSU_SNOW_GAME_EXT_ID}%" in mpsk[0]
    assert session.player is not None
    assert session.player.room_id == CARD_JITSU_SNOW_GAME_EXT_ID


@pytest.mark.parametrize("capability", [Capability.AS2, Capability.AS3])
async def test_join_snow_dojo_does_not_emit_mpsk(capability: Capability) -> None:
    engine = WorldEngine(world_id="1", capacity=50)
    router = build_world_router()
    session = memory_session("s")
    session.player = _player(3, capability=capability)
    await engine.attach_session(session, session.player)
    session.phase = ConnectionPhase.WORLD
    session.outbound.clear()
    deps = HandlerDeps().bind(session, engine)

    ok = await router.dispatch(
        ConnectionPhase.WORLD,
        decode_packet(f"%xt%j%jr%-1%0%0%{SNOW_DOJO_EXT_ID}%"),
        deps,
        session=session,
    )
    assert ok
    assert not _mpsk_lines(session.outbound)
    assert session.player is not None
    assert session.player.room_id == SNOW_DOJO_EXT_ID


@pytest.mark.parametrize("capability", [Capability.AS2, Capability.AS3])
async def test_jsen_in_snow_rooms_is_silent(capability: Capability) -> None:
    engine = WorldEngine(world_id="1", capacity=50)
    router = build_world_router()
    session = memory_session("s")
    session.player = _player(9, capability=capability)
    await engine.attach_session(session, session.player)
    session.phase = ConnectionPhase.WORLD
    await engine.rooms.join(session, CARD_JITSU_SNOW_GAME_EXT_ID)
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


def test_multiplayer_session_key_packet_shape() -> None:
    assert MultiplayerSessionKeyPacket(
        room_id=996,
        session_key="deadbeef-cafebabe",
    ).encode() == "%xt%mpsk%996%deadbeef-cafebabe%smart%"
