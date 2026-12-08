"""Integration: two sessions join world/room, capacity, disconnect cleanup."""

from __future__ import annotations

import pytest

from timesio.domain.player import PlayerRuntime
from timesio.domain.room import RoomDefinition
from timesio.domain.session import memory_session
from timesio.domain.world import WorldEngine
from timesio.enums import RoomKind
from timesio.errors import RoomError
from timesio.infra.postgres import FakePostgres
from timesio.infra.redis import FakeRedis


@pytest.mark.asyncio
async def test_two_clients_room_and_disconnect_with_fakes() -> None:
    _pg = FakePostgres()
    _redis = FakeRedis()
    engine = WorldEngine(world_id="1", capacity=100)
    engine.rooms.register(
        RoomDefinition(internal_id=50, ext_id=150, name="dock", max_users=2, kind=RoomKind.PLACE)
    )

    s1 = memory_session("s1")
    s2 = memory_session("s2")
    s3 = memory_session("s3")
    await engine.attach_session(s1, PlayerRuntime(penguin_id=1, nickname="one"))
    await engine.attach_session(s2, PlayerRuntime(penguin_id=2, nickname="two"))
    await engine.attach_session(s3, PlayerRuntime(penguin_id=3, nickname="three"))

    await engine.join_server(s1)  # town
    r1 = await engine.rooms.join(s1, 150, x=0, y=0)
    r2 = await engine.rooms.join(s2, 150, x=1, y=1)
    assert not isinstance(r1, RoomError)
    assert not isinstance(r2, RoomError)

    full = await engine.rooms.join(s3, 150)
    assert full is RoomError.FULL

    await engine.disconnect(s1)
    assert engine.rooms.room_of(1) is None
    assert 1 not in engine.rooms.get_by_ext(150).occupants  # type: ignore[union-attr]
    assert any(p == "%xt%rp%50%1%" for p in s2.outbound)

    await _pg.dispose()
    await _redis.aclose()


@pytest.mark.asyncio
async def test_login_info_cli_smoke() -> None:
    from timesio.__main__ import main

    main(["info"])
