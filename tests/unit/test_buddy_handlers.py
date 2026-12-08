"""Buddy / friends-list XT handlers: ``b#gb`` / ``bf`` / ``br`` / ``ba`` / ``rb``."""

from __future__ import annotations

import pytest

from timesio.domain.friends import FriendService, MemoryFriendStore
from timesio.domain.player import PlayerRuntime
from timesio.domain.presence import PresenceService
from timesio.domain.session import memory_session
from timesio.domain.world import WorldEngine
from timesio.enums import (
    BuddyAction,
    Capability,
    ConnectionPhase,
    FriendshipStatus,
    XtCategory,
    xt_action_key,
)
from timesio.infra.redis import FakeRedis
from timesio.protocol.adapters.buddy import buddy_row_token
from timesio.protocol.codec import decode_packet
from timesio.protocol.handlers import (
    BuddyAcceptBody,
    BuddyFindBody,
    BuddyRemoveBody,
    BuddyRequestBody,
    buddy_router,
    build_world_router,
)
from timesio.protocol.packets import (
    BuddyAcceptPacket,
    BuddyFindPacket,
    BuddyRequestPacket,
    GetBuddiesPacket,
    RemoveBuddyPacket,
)
from timesio.protocol.router import HandlerDeps, body_from_packet


def _player(pid: int, **kwargs: object) -> PlayerRuntime:
    kwargs.setdefault("nickname", f"p{pid}")
    return PlayerRuntime(penguin_id=pid, **kwargs)  # type: ignore[arg-type]


def _engine(*, with_presence: bool = False) -> WorldEngine:
    store = MemoryFriendStore()
    friends = FriendService(store=store)
    friends.bind_nicknames({2: "p2", 3: "p3"})
    presence = None
    if with_presence:
        presence = PresenceService(redis=FakeRedis(), world_id="1")
        friends.presence = presence
    return WorldEngine(world_id="1", capacity=50, friends=friends, presence=presence)


def test_buddy_action_keys_and_bodies() -> None:
    assert xt_action_key(XtCategory.BUDDY, BuddyAction.GET_BUDDIES) == "b#gb"
    assert xt_action_key(XtCategory.BUDDY, BuddyAction.BUDDY_FIND) == "b#bf"
    assert xt_action_key(XtCategory.BUDDY, BuddyAction.BUDDY_REQUEST) == "b#br"
    assert xt_action_key(XtCategory.BUDDY, BuddyAction.BUDDY_ACCEPT) == "b#ba"
    assert xt_action_key(XtCategory.BUDDY, BuddyAction.BUDDY_REMOVE) == "b#rb"

    find = body_from_packet(BuddyFindBody, decode_packet("%xt%b%bf%-1%2%"))
    assert isinstance(find, BuddyFindBody)
    assert find.buddy_id == 2

    request = body_from_packet(BuddyRequestBody, decode_packet("%xt%b%br%-1%2%"))
    assert isinstance(request, BuddyRequestBody)
    assert request.buddy_id == 2

    accept = body_from_packet(BuddyAcceptBody, decode_packet("%xt%b%ba%-1%2%"))
    assert isinstance(accept, BuddyAcceptBody)
    assert accept.buddy_id == 2

    remove = body_from_packet(BuddyRemoveBody, decode_packet("%xt%b%rb%-1%2%"))
    assert isinstance(remove, BuddyRemoveBody)
    assert remove.buddy_id == 2


def test_buddy_packets_encode() -> None:
    assert GetBuddiesPacket(rows=(), room_id=-1).encode() == "%xt%gb%-1%"
    assert GetBuddiesPacket(rows=("2|bob|1",), room_id=5).encode() == "%xt%gb%5%2|bob|1%"
    assert BuddyFindPacket(place_ext_id=110, room_id=1).encode() == "%xt%bf%1%110%"
    assert (
        BuddyRequestPacket(penguin_id=1, nickname="alice", room_id=-1).encode()
        == "%xt%br%-1%1%alice%"
    )
    assert (
        BuddyAcceptPacket(buddy_id=2, nickname="bob", online=1, room_id=3).encode()
        == "%xt%ba%3%2%bob%1%"
    )
    assert RemoveBuddyPacket(buddy_id=2, room_id=-1).encode() == "%xt%rb%-1%2%"


def test_buddy_router_mounts_on_world_router() -> None:
    router = build_world_router()
    assert buddy_router.prefix is XtCategory.BUDDY
    keys = {key for (_phase, key) in router._handlers}  # noqa: SLF001
    assert "b#gb" in keys
    assert "b#bf" in keys
    assert "b#br" in keys
    assert "b#ba" in keys
    assert "b#rb" in keys


@pytest.mark.asyncio
async def test_list_request_accept_remove_as2_as3() -> None:
    for capability in (Capability.AS2, Capability.AS3):
        engine = _engine()
        assert engine.friends is not None
        owner = _player(1, capability=capability)
        buddy = _player(2, capability=capability)
        owner_session = memory_session(f"owner-{capability.value}", owner)
        buddy_session = memory_session(f"buddy-{capability.value}", buddy)
        await engine.attach_session(owner_session, owner)
        await engine.attach_session(buddy_session, buddy)
        owner_session.phase = ConnectionPhase.WORLD
        buddy_session.phase = ConnectionPhase.WORLD
        router = build_world_router()
        owner_deps = HandlerDeps().bind(owner_session, engine)
        buddy_deps = HandlerDeps().bind(buddy_session, engine)

        ok = await router.dispatch(
            ConnectionPhase.WORLD,
            decode_packet("%xt%b%gb%-1%"),
            owner_deps,
            session=owner_session,
        )
        assert ok
        assert owner_session.outbound[-1] == GetBuddiesPacket(rows=(), room_id=-1).encode()

        owner_session.outbound.clear()
        buddy_session.outbound.clear()
        ok = await router.dispatch(
            ConnectionPhase.WORLD,
            decode_packet("%xt%b%br%-1%2%"),
            owner_deps,
            session=owner_session,
        )
        assert ok
        assert owner_session.outbound == []
        assert buddy_session.outbound[-1] == BuddyRequestPacket(
            penguin_id=1,
            nickname="p1",
            room_id=-1,
        ).encode()
        pending = await engine.friends.get_friendship(1, 2)
        assert pending is not None
        assert pending.status is FriendshipStatus.PENDING

        buddy_session.outbound.clear()
        ok = await router.dispatch(
            ConnectionPhase.WORLD,
            decode_packet("%xt%b%ba%-1%1%"),
            buddy_deps,
            session=buddy_session,
        )
        assert ok
        assert buddy_session.outbound[-1] == BuddyAcceptPacket(
            buddy_id=1,
            nickname="p1",
            online=1,
            room_id=-1,
        ).encode()
        assert owner_session.outbound[-1] == BuddyAcceptPacket(
            buddy_id=2,
            nickname="p2",
            online=1,
            room_id=-1,
        ).encode()
        assert 1 in buddy.friend_ids
        assert 2 in owner.friend_ids

        owner_session.outbound.clear()
        ok = await router.dispatch(
            ConnectionPhase.WORLD,
            decode_packet("%xt%b%gb%-1%"),
            owner_deps,
            session=owner_session,
        )
        assert ok
        entries = await engine.friends.list_buddy_entries(1)
        assert owner_session.outbound[-1] == GetBuddiesPacket(
            rows=(buddy_row_token(entries[0]),),
            room_id=-1,
        ).encode()
        assert owner.friend_ids == {2}

        owner_session.outbound.clear()
        buddy_session.outbound.clear()
        ok = await router.dispatch(
            ConnectionPhase.WORLD,
            decode_packet("%xt%b%rb%-1%2%"),
            owner_deps,
            session=owner_session,
        )
        assert ok
        assert owner_session.outbound[-1] == RemoveBuddyPacket(
            buddy_id=2,
            room_id=-1,
        ).encode()
        assert buddy_session.outbound[-1] == RemoveBuddyPacket(
            buddy_id=1,
            room_id=-1,
        ).encode()
        assert await engine.friends.list_friends(1) == []
        assert 2 not in owner.friend_ids
        assert 1 not in buddy.friend_ids


@pytest.mark.asyncio
async def test_find_buddy_live_room_and_presence() -> None:
    engine = _engine(with_presence=True)
    assert engine.friends is not None
    assert engine.presence is not None

    owner = _player(1)
    buddy = _player(2)
    owner_session = memory_session("owner", owner)
    buddy_session = memory_session("buddy", buddy)
    await engine.attach_session(owner_session, owner)
    await engine.attach_session(buddy_session, buddy)
    owner_session.phase = ConnectionPhase.WORLD
    buddy_session.phase = ConnectionPhase.WORLD

    await engine.friends.store.upsert_edge(1, 2, FriendshipStatus.ACCEPTED)
    await engine.friends.store.upsert_edge(2, 1, FriendshipStatus.ACCEPTED)
    owner.friend_ids.add(2)

    await engine.rooms.join(buddy_session, 110, x=0, y=0)
    await engine.presence.set_place(2, "110")

    router = build_world_router()
    deps = HandlerDeps().bind(owner_session, engine)
    ok = await router.dispatch(
        ConnectionPhase.WORLD,
        decode_packet("%xt%b%bf%-1%2%"),
        deps,
        session=owner_session,
    )
    assert ok
    assert owner_session.outbound[-1] == BuddyFindPacket(
        place_ext_id=110,
        room_id=-1,
    ).encode()


@pytest.mark.asyncio
async def test_find_offline_and_unknown_silent() -> None:
    engine = _engine(with_presence=True)
    assert engine.friends is not None
    player = _player(1)
    session = memory_session("s", player)
    await engine.attach_session(session, player)
    session.phase = ConnectionPhase.WORLD
    await engine.friends.store.upsert_edge(1, 2, FriendshipStatus.ACCEPTED)

    router = build_world_router()
    deps = HandlerDeps().bind(session, engine)

    ok = await router.dispatch(
        ConnectionPhase.WORLD,
        decode_packet("%xt%b%bf%-1%2%"),
        deps,
        session=session,
    )
    assert ok
    assert session.outbound == []

    ok = await router.dispatch(
        ConnectionPhase.WORLD,
        decode_packet("%xt%b%bf%-1%99%"),
        deps,
        session=session,
    )
    assert ok
    assert session.outbound == []


@pytest.mark.asyncio
async def test_request_already_friends_and_accept_missing_silent() -> None:
    engine = _engine()
    assert engine.friends is not None
    await engine.friends.store.upsert_edge(1, 2, FriendshipStatus.ACCEPTED)

    owner = _player(1)
    buddy = _player(2)
    owner_session = memory_session("owner", owner)
    buddy_session = memory_session("buddy", buddy)
    await engine.attach_session(owner_session, owner)
    await engine.attach_session(buddy_session, buddy)
    owner_session.phase = ConnectionPhase.WORLD
    buddy_session.phase = ConnectionPhase.WORLD
    router = build_world_router()
    owner_deps = HandlerDeps().bind(owner_session, engine)
    buddy_deps = HandlerDeps().bind(buddy_session, engine)

    ok = await router.dispatch(
        ConnectionPhase.WORLD,
        decode_packet("%xt%b%br%-1%2%"),
        owner_deps,
        session=owner_session,
    )
    assert ok
    assert owner_session.outbound == []
    assert buddy_session.outbound == []

    ok = await router.dispatch(
        ConnectionPhase.WORLD,
        decode_packet("%xt%b%ba%-1%1%"),
        buddy_deps,
        session=buddy_session,
    )
    assert ok
    assert buddy_session.outbound == []


@pytest.mark.asyncio
async def test_remove_missing_silent() -> None:
    engine = _engine()
    player = _player(1)
    session = memory_session("s", player)
    await engine.attach_session(session, player)
    session.phase = ConnectionPhase.WORLD
    router = build_world_router()
    deps = HandlerDeps().bind(session, engine)

    ok = await router.dispatch(
        ConnectionPhase.WORLD,
        decode_packet("%xt%b%rb%-1%99%"),
        deps,
        session=session,
    )
    assert ok
    assert session.outbound == []
