"""WorldEngine capacity, join-server spine, disconnect cleanup."""

from __future__ import annotations

import pytest

from timesio.domain.player import PlayerRuntime
from timesio.domain.session import memory_session
from timesio.domain.world import WorldEngine


@pytest.mark.asyncio
async def test_world_capacity_rejects_211() -> None:
    engine = WorldEngine(world_id="1", capacity=1)
    a = memory_session("a")
    b = memory_session("b")
    assert engine.attach_session(a, PlayerRuntime(penguin_id=1, nickname="a")) is None
    err = engine.attach_session(b, PlayerRuntime(penguin_id=2, nickname="b"))
    assert err is not None
    assert err.encode() == "%xt%e%-1%211%"


@pytest.mark.asyncio
async def test_already_online_rejects_3() -> None:
    engine = WorldEngine(world_id="1", capacity=10)
    a = memory_session("a")
    b = memory_session("b")
    assert engine.attach_session(a, PlayerRuntime(penguin_id=1, nickname="a")) is None
    err = engine.attach_session(b, PlayerRuntime(penguin_id=1, nickname="a"))
    assert err is not None
    assert err.encode() == "%xt%e%-1%3%"


@pytest.mark.asyncio
async def test_join_server_lands_in_default_room() -> None:
    engine = WorldEngine(world_id="1", capacity=50, default_room_ext_id=100)
    session = memory_session("s")
    engine.attach_session(session, PlayerRuntime(penguin_id=7, nickname="seven"))
    packets = await engine.join_server(session)
    assert any(p.startswith("%xt%js%") for p in packets)
    assert any(p.startswith("%xt%jr%1%100%") for p in packets)
    assert engine.rooms.room_of(7) is engine.rooms.get_by_ext(100)


@pytest.mark.asyncio
async def test_disconnect_clears_population_and_room() -> None:
    engine = WorldEngine(world_id="1", capacity=50)
    session = memory_session("s")
    engine.attach_session(session, PlayerRuntime(penguin_id=9, nickname="nine"))
    await engine.join_server(session)
    await engine.disconnect(session)
    assert engine.population == 0
    assert engine.rooms.room_of(9) is None
    assert session.closed is True
