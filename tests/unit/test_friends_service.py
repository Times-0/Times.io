"""Friends presence spine: FriendStore / FriendService + Redis jump targets."""

from __future__ import annotations

import pytest

from timesio.domain.friends import BuddyListEntry, FriendError, FriendService, MemoryFriendStore
from timesio.domain.presence import PresenceService
from timesio.domain.registry import RedisWorldRegistry
from timesio.enums import FriendshipStatus, RedisKeyPrefix
from timesio.infra.redis import FakeRedis


@pytest.mark.asyncio
async def test_add_accept_list_remove_stubs() -> None:
    service = FriendService(store=MemoryFriendStore())

    pending = await service.add_friend(1, 2)
    assert pending.status is FriendshipStatus.PENDING
    assert await service.list_friends(1) == []
    listed_pending = await service.list_friends(1, status=FriendshipStatus.PENDING)
    assert [edge.friend_id for edge in listed_pending] == [2]

    accepted = await service.accept_friend(2, 1)
    assert accepted is not None
    assert accepted.status is FriendshipStatus.ACCEPTED
    assert [edge.friend_id for edge in await service.list_friends(1)] == [2]
    assert [edge.friend_id for edge in await service.list_friends(2)] == [1]

    assert await service.accept_friend(2, 1) is None  # already accepted, no pending
    assert await service.remove_friend(1, 2) == 2
    assert await service.list_friends(1) == []
    assert await service.list_friends(2) == []


@pytest.mark.asyncio
async def test_add_friend_idempotent_when_accepted() -> None:
    store = MemoryFriendStore()
    await store.upsert_edge(3, 4, FriendshipStatus.ACCEPTED)
    service = FriendService(store=store)
    edge = await service.add_friend(3, 4)
    assert edge.status is FriendshipStatus.ACCEPTED


@pytest.mark.asyncio
async def test_add_friend_rejects_blocked() -> None:
    store = MemoryFriendStore()
    await store.upsert_edge(5, 6, FriendshipStatus.BLOCKED)
    service = FriendService(store=store)
    with pytest.raises(FriendError, match="blocked"):
        await service.add_friend(5, 6)


@pytest.mark.asyncio
async def test_cannot_friend_self() -> None:
    service = FriendService(store=MemoryFriendStore())
    with pytest.raises(FriendError, match="self"):
        await service.add_friend(9, 9)


@pytest.mark.asyncio
async def test_list_buddy_entries_and_find_place() -> None:
    redis = FakeRedis()
    presence = PresenceService(redis=redis, world_id="blizzard")
    await presence.join_world(20)
    await presence.set_place(20, "110")

    store = MemoryFriendStore()
    await store.upsert_edge(10, 20, FriendshipStatus.ACCEPTED)
    service = FriendService(store=store, presence=presence)
    service.bind_nicknames({20: "p20"})

    entries = await service.list_buddy_entries(10)
    assert entries == [BuddyListEntry(friend_id=20, nickname="p20", online=True)]
    assert await service.find_place_ext_id(10, 20) == 110
    assert await service.find_place_ext_id(10, 99) is None
    assert await service.accepted_friend_ids(10) == {20}


@pytest.mark.asyncio
async def test_presence_query_and_jump_target_via_registry() -> None:
    redis = FakeRedis()
    presence_a = PresenceService(redis=redis, world_id="blizzard")
    presence_b = PresenceService(redis=redis, world_id="frostbite")
    registry = RedisWorldRegistry(redis=redis)

    await registry.register("blizzard", "10.0.0.2", 9875, name="Blizzard", capacity=200)
    await registry.register("frostbite", "10.0.0.3", 9876, name="Frostbite", capacity=200)

    await presence_a.join_world(10)
    await presence_a.set_place(10, "100")
    await presence_b.join_world(20)
    await presence_b.set_place(20, "200")

    store = MemoryFriendStore()
    await store.upsert_edge(10, 20, FriendshipStatus.ACCEPTED)
    await store.upsert_edge(20, 10, FriendshipStatus.ACCEPTED)

    # Service bound to any presence client sharing Redis + registry.
    service = FriendService(store=store, presence=presence_a, registry=registry)

    rows = await service.list_presence(10)
    assert len(rows) == 1
    edge, presence = rows[0]
    assert edge.friend_id == 20
    assert presence.online is True
    assert presence.place == "200"
    assert presence.world_id == "frostbite"

    target = await service.jump_target(10, 20)
    assert target is not None
    assert target.online is True
    assert target.world_id == "frostbite"
    assert target.host == "10.0.0.3"
    assert target.port == 9876
    assert target.place == "200"
    assert target.world_name == "Frostbite"

    offline = await service.jump_target(20, 10)
    assert offline is not None
    # 10 still online on blizzard
    assert offline.online is True
    assert offline.host == "10.0.0.2"
    assert offline.port == 9875

    await presence_b.leave_world(20)
    gone = await service.jump_target(10, 20)
    assert gone is not None
    assert gone.online is False
    assert gone.host is None


@pytest.mark.asyncio
async def test_jump_target_requires_accepted_friendship() -> None:
    redis = FakeRedis()
    presence = PresenceService(redis=redis, world_id="1")
    registry = RedisWorldRegistry(redis=redis)
    await registry.register("1", "127.0.0.1", 9875)
    await presence.join_world(2)

    store = MemoryFriendStore()
    await store.upsert_edge(1, 2, FriendshipStatus.PENDING)
    service = FriendService(store=store, presence=presence, registry=registry)

    assert await service.jump_target(1, 2) is None
    assert await service.jump_target(1, 99) is None


@pytest.mark.asyncio
async def test_presence_helpers_on_presence_service() -> None:
    redis = FakeRedis()
    presence = PresenceService(redis=redis, world_id="7")
    assert await presence.is_online(1) is False
    assert await presence.get_place(1) is None

    await presence.join_world(1)
    assert await presence.is_online(1) is True
    assert await presence.get_place(1) == "7"
    assert await presence.member_of_world(1, "7") is True
    assert await presence.member_of_world(1, "8") is False
    assert await redis.get(f"{RedisKeyPrefix.ONLINE.value}:1") == b"7"

    await presence.set_place(1, "110")
    assert await presence.get_place(1) == "110"
    assert await presence.member_of_world(1, "7") is True


@pytest.mark.asyncio
async def test_jump_target_online_without_registry_entry() -> None:
    redis = FakeRedis()
    presence = PresenceService(redis=redis, world_id="solo")
    await presence.join_world(2)
    store = MemoryFriendStore()
    await store.upsert_edge(1, 2, FriendshipStatus.ACCEPTED)
    service = FriendService(store=store, presence=presence, registry=None)

    target = await service.jump_target(1, 2)
    assert target is not None
    assert target.online is True
    assert target.world_id == "solo"
    assert target.host is None
    assert target.port is None
