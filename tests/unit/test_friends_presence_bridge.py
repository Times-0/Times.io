"""FriendsPresenceBridge: FriendService → Friends-cp + Firebase stubs."""

from __future__ import annotations

import pytest

from timesio.domain.friends import BuddyListEntry, FriendService, MemoryFriendStore
from timesio.domain.friends_presence_bridge import FriendsPresenceBridge
from timesio.domain.presence import PresenceService
from timesio.domain.world import WorldEngine
from timesio.enums import FriendsCpPresenceState, FriendshipStatus
from timesio.infra.redis import FakeRedis


@pytest.mark.asyncio
async def test_publish_online_and_offline_mirrors_both_planes() -> None:
    redis = FakeRedis()
    presence = PresenceService(redis=redis, world_id="blizzard")
    await presence.join_world(10)
    await presence.set_place(10, "100")

    friends = FriendService(presence=presence)
    friends.bind_nicknames({10: "hero"})
    bridge = FriendsPresenceBridge(friends=friends)

    snap = await bridge.publish_online(10)
    assert snap.state is FriendsCpPresenceState.ONLINE
    assert snap.place == "100"
    assert snap.nickname == "hero"

    fb = await bridge.firebase_presence(10)
    assert fb is not None
    assert fb.uid == "stub-uid-10"
    assert fb.state is FriendsCpPresenceState.ONLINE
    assert fb.world_id == "blizzard"

    cleared = await bridge.publish_offline(10)
    assert cleared is not None
    assert cleared.state is FriendsCpPresenceState.OFFLINE
    plane_snap = await bridge.plane.get_presence(10)
    assert plane_snap is not None
    assert plane_snap.state is FriendsCpPresenceState.OFFLINE


@pytest.mark.asyncio
async def test_roster_and_xt_buddy_hook() -> None:
    redis = FakeRedis()
    presence = PresenceService(redis=redis, world_id="blizzard")
    await presence.join_world(20)
    await presence.set_place(20, "110")

    store = MemoryFriendStore()
    await store.upsert_edge(10, 20, FriendshipStatus.ACCEPTED)
    friends = FriendService(store=store, presence=presence)
    friends.bind_nicknames({20: "pal"})
    bridge = FriendsPresenceBridge(friends=friends)
    await bridge.plane.set_best_friend(10, 20, pinned=True)

    roster = await bridge.roster(10)
    assert len(roster) == 1
    assert roster[0].friend_id == 20
    assert roster[0].best_friend is True
    assert roster[0].online is True

    xt_rows = await bridge.roster_from_buddy_xt(
        10,
        [BuddyListEntry(friend_id=20, nickname="pal", online=True)],
    )
    assert xt_rows[0].best_friend is True


@pytest.mark.asyncio
async def test_world_engine_wires_friends_presence_bridge() -> None:
    engine = WorldEngine(world_id="blizzard", capacity=50)
    assert engine.friends is not None
    assert engine.friends_presence is not None
    assert engine.friends_presence.friends is engine.friends

    custom = FriendService(store=MemoryFriendStore())
    bridge = FriendsPresenceBridge(friends=FriendService())
    engine2 = WorldEngine(
        world_id="frost",
        capacity=10,
        friends=custom,
        friends_presence=bridge,
        seed_builtin_places=False,
        seed_builtin_waddles=False,
        seed_builtin_tables=False,
        seed_builtin_games=False,
    )
    assert engine2.friends_presence.friends is custom
