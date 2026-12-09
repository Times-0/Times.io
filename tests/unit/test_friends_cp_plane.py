"""Friends-cp social-plane memory adapter + FriendService bridge."""

from __future__ import annotations

import pytest

from timesio.domain.friends import BuddyListEntry, FriendService, MemoryFriendStore
from timesio.domain.friends_cp import (
    FriendsCpBridge,
    FriendsCpError,
    FriendsCpPresenceSnapshot,
    MemoryFriendsCpPlane,
)
from timesio.domain.presence import PresenceService
from timesio.enums import FriendsCpEventKind, FriendsCpPresenceState, FriendshipStatus
from timesio.infra.redis import FakeRedis


@pytest.mark.asyncio
async def test_memory_plane_presence_best_friend_and_character() -> None:
    plane = MemoryFriendsCpPlane()
    snap = FriendsCpPresenceSnapshot(
        penguin_id=10,
        state=FriendsCpPresenceState.ONLINE,
        world_id="blizzard",
        place="100",
        nickname="p10",
    )
    await plane.publish_presence(snap)
    assert await plane.get_presence(10) == snap

    await plane.set_best_friend(10, 20, pinned=True)
    assert await plane.list_best_friends(10) == frozenset({20})
    await plane.set_best_friend(10, 20, pinned=False)
    assert await plane.list_best_friends(10) == frozenset()

    await plane.add_character_buddy(10, 1)
    assert await plane.list_character_buddies(10) == frozenset({1})

    await plane.clear_presence(10)
    cleared = await plane.get_presence(10)
    assert cleared is not None
    assert cleared.state is FriendsCpPresenceState.OFFLINE

    events = await plane.drain_events()
    kinds = [event.kind for event in events]
    assert FriendsCpEventKind.PRESENCE_CHANGED in kinds
    assert FriendsCpEventKind.BEST_FRIEND_CHANGED in kinds
    assert FriendsCpEventKind.CHARACTER_BUDDY_ADDED in kinds
    assert await plane.drain_events() == []


@pytest.mark.asyncio
async def test_best_friend_rejects_self() -> None:
    plane = MemoryFriendsCpPlane()
    with pytest.raises(FriendsCpError, match="self"):
        await plane.set_best_friend(3, 3, pinned=True)


@pytest.mark.asyncio
async def test_bridge_roster_orders_best_then_online() -> None:
    redis = FakeRedis()
    presence = PresenceService(redis=redis, world_id="blizzard")
    await presence.join_world(20)
    await presence.set_place(20, "110")
    await presence.join_world(30)
    await presence.set_place(30, "120")

    store = MemoryFriendStore()
    await store.upsert_edge(10, 20, FriendshipStatus.ACCEPTED)
    await store.upsert_edge(10, 30, FriendshipStatus.ACCEPTED)
    await store.upsert_edge(10, 40, FriendshipStatus.ACCEPTED)
    friends = FriendService(store=store, presence=presence)
    friends.bind_nicknames({20: "online-a", 30: "online-b", 40: "offline-c"})

    plane = MemoryFriendsCpPlane()
    await plane.set_best_friend(10, 40, pinned=True)
    bridge = FriendsCpBridge(friends=friends, plane=plane)

    online = await bridge.sync_online(20)
    assert online.state is FriendsCpPresenceState.ONLINE
    assert online.place == "110"

    roster = await bridge.roster(10)
    assert [row.friend_id for row in roster] == [40, 20, 30]
    assert roster[0].best_friend is True
    assert roster[0].online is False
    assert roster[1].online is True


@pytest.mark.asyncio
async def test_roster_from_buddy_entries_xt_hook() -> None:
    plane = MemoryFriendsCpPlane()
    await plane.set_best_friend(1, 3, pinned=True)
    bridge = FriendsCpBridge(friends=FriendService(), plane=plane)
    rows = await bridge.roster_from_buddy_entries(
        1,
        [
            BuddyListEntry(friend_id=2, nickname="b", online=True),
            BuddyListEntry(friend_id=3, nickname="c", online=False),
        ],
    )
    assert [row.friend_id for row in rows] == [3, 2]
    assert rows[0].best_friend is True
