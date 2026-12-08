"""Redis multi-world host:port registry (FakeRedis)."""

from __future__ import annotations

import pytest

from timesio.auth.dto import WorldEndpoint
from timesio.auth.worlds import MemoryWorldCatalog, WorldDirectory
from timesio.domain.player import PlayerRuntime
from timesio.domain.presence import PresenceService
from timesio.domain.registry import RedisWorldRegistry, WorldInstance
from timesio.domain.session import memory_session
from timesio.domain.world import WorldEngine
from timesio.enums import RedisKeyPrefix
from timesio.infra.redis import FakeRedis


@pytest.mark.asyncio
async def test_register_heartbeat_deregister_and_lookup() -> None:
    redis = FakeRedis()
    registry = RedisWorldRegistry(redis=redis, ttl_seconds=30)

    registered = await registry.register(
        "blizzard",
        "10.0.0.2",
        9875,
        name="Blizzard",
        capacity=300,
        population=0,
    )
    assert registered == WorldInstance(
        world_id="blizzard",
        host="10.0.0.2",
        port=9875,
        name="Blizzard",
        population=0,
        capacity=300,
    )
    assert redis._ttls[f"{RedisKeyPrefix.SERVER.value}:blizzard"] == 30

    got = await registry.get("blizzard")
    assert got is not None
    assert got.host == "10.0.0.2"
    assert got.port == 9875

    assert await registry.heartbeat("blizzard", population=12) is True
    assert await registry.population("blizzard") == 12
    refreshed = await registry.get("blizzard")
    assert refreshed is not None
    assert refreshed.population == 12

    assert await registry.heartbeat("missing", population=1) is False

    listed = await registry.list_instances()
    assert [i.world_id for i in listed] == ["blizzard"]

    assert await registry.deregister("blizzard") is True
    assert await registry.get("blizzard") is None
    assert await registry.list_instances() == []
    assert await registry.deregister("blizzard") is False


@pytest.mark.asyncio
async def test_register_population_from_users_set() -> None:
    redis = FakeRedis()
    presence = PresenceService(redis=redis, world_id="1")
    await presence.join_world(10)
    await presence.join_world(11)
    registry = RedisWorldRegistry(redis=redis)

    instance = await registry.register("1", "127.0.0.1", 9875, name="Times")
    assert instance.population == 2
    assert await registry.refresh_population("1") == 2

    await presence.leave_world(10)
    assert await registry.refresh_population("1") == 1
    assert (await registry.get("1")).population == 1  # type: ignore[union-attr]


@pytest.mark.asyncio
async def test_list_instances_prunes_stale_index() -> None:
    redis = FakeRedis()
    registry = RedisWorldRegistry(redis=redis)
    await registry.register("a", "127.0.0.1", 1)
    await redis.sadd(RedisKeyPrefix.SERVERS.value, "ghost")
    instances = await registry.list_instances()
    assert [i.world_id for i in instances] == ["a"]
    members = await redis.smembers(RedisKeyPrefix.SERVERS.value)
    assert {m.decode() for m in members} == {"a"}


@pytest.mark.asyncio
async def test_multi_world_directory_uses_live_registry() -> None:
    redis = FakeRedis()
    registry = RedisWorldRegistry(redis=redis)
    await registry.register(
        "blizzard",
        "10.0.0.2",
        9875,
        name="Blizzard",
        capacity=300,
        population=4,
    )
    await registry.register(
        "frostbite",
        "10.0.0.3",
        9876,
        name="Frostbite",
        capacity=200,
        population=1,
    )
    catalog = MemoryWorldCatalog(
        worlds=[
            WorldEndpoint(
                world_id="blizzard",
                name="CatalogBlizzard",
                host="0.0.0.0",
                port=1,
                population=0,
                capacity=999,
            ),
            WorldEndpoint(
                world_id="frostbite",
                name="CatalogFrostbite",
                host="0.0.0.0",
                port=2,
                population=0,
                capacity=200,
            ),
        ]
    )
    directory = WorldDirectory(catalog=catalog, registry=registry)
    endpoints = await directory.list_endpoints()
    assert [(e.world_id, e.host, e.port, e.population) for e in endpoints] == [
        ("blizzard", "10.0.0.2", 9875, 4),
        ("frostbite", "10.0.0.3", 9876, 1),
    ]
    bars = WorldDirectory.encode_world_bars(endpoints)
    assert "10.0.0.2,9875,4" in bars
    assert "10.0.0.3,9876,1" in bars


@pytest.mark.asyncio
async def test_directory_falls_back_to_catalog_when_registry_empty() -> None:
    redis = FakeRedis()
    registry = RedisWorldRegistry(redis=redis)
    presence = PresenceService(redis=redis, world_id="1")
    await presence.join_world(7)
    catalog = MemoryWorldCatalog(
        worlds=[
            WorldEndpoint(
                world_id="1",
                name="Times",
                host="127.0.0.1",
                port=9875,
                population=0,
            )
        ]
    )
    directory = WorldDirectory(catalog=catalog, presence=presence, registry=registry)
    endpoints = await directory.list_endpoints()
    assert len(endpoints) == 1
    assert endpoints[0].population == 1
    assert endpoints[0].host == "127.0.0.1"


@pytest.mark.asyncio
async def test_world_engine_refresh_population_on_join_leave() -> None:
    redis = FakeRedis()
    presence = PresenceService(redis=redis, world_id="w1")
    registry = RedisWorldRegistry(redis=redis)
    await registry.register("w1", "127.0.0.1", 9875, name="W1")
    engine = WorldEngine(
        world_id="w1",
        capacity=50,
        presence=presence,
        registry=registry,
    )
    session = memory_session("s")
    err = await engine.attach_session(session, PlayerRuntime(penguin_id=9, nickname="nine"))
    assert err is None
    assert await registry.population("w1") == 1

    await engine.disconnect(session)
    assert await registry.population("w1") == 0
