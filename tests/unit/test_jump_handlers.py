"""Jump-line confirm XT (`q#sj`) — AS2 + AS3 + Redis confirm handoff."""

from __future__ import annotations

import pytest

from timesio.domain.friends import FriendService, MemoryFriendStore
from timesio.domain.player import PlayerRuntime
from timesio.domain.presence import PresenceService
from timesio.domain.registry import RedisWorldRegistry
from timesio.domain.session import memory_session
from timesio.domain.world import WorldEngine
from timesio.enums import (
    Capability,
    ConnectionPhase,
    FriendshipStatus,
    JumpAction,
    JumpLineMode,
    XtCategory,
    xt_action_key,
)
from timesio.infra.redis import FakeRedis
from timesio.protocol.codec import decode_packet
from timesio.protocol.handlers import ServerJumpBody, build_world_router, jump_router
from timesio.protocol.packets import ServerJumpLeavingPacket, ServerJumpPacket
from timesio.protocol.router import HandlerDeps, body_from_packet


def _player(pid: int, **kwargs: object) -> PlayerRuntime:
    kwargs.setdefault("nickname", f"p{pid}")
    return PlayerRuntime(penguin_id=pid, **kwargs)  # type: ignore[arg-type]


def _engine(*, presence: PresenceService | None = None) -> WorldEngine:
    return WorldEngine(world_id="blizzard", capacity=50, presence=presence)


def test_jump_action_keys_and_bodies() -> None:
    assert xt_action_key(XtCategory.JUMP, JumpAction.SERVER_JUMP) == "q#sj"
    assert JumpLineMode.JUMP_LINE == "jumpline"

    jumpline = body_from_packet(
        ServerJumpBody,
        decode_packet("%xt%q%sj%1%jumpline%"),
    )
    assert isinstance(jumpline, ServerJumpBody)
    assert jumpline.mode == JumpLineMode.JUMP_LINE

    plain = body_from_packet(ServerJumpBody, decode_packet("%xt%q%sj%1%"))
    assert isinstance(plain, ServerJumpBody)
    assert plain.mode == ""


def test_jump_packets_encode() -> None:
    assert ServerJumpPacket(
        jumpline=1,
        confirm_token="tok",
        room_id=7,
    ).encode() == "%xt%sj%7%1%tok%"
    assert ServerJumpLeavingPacket(penguin_id=9, room_id=7).encode() == "%xt%sjf%7%9%"


def test_jump_router_mounts_on_world_router() -> None:
    router = build_world_router()
    assert jump_router.prefix is XtCategory.JUMP
    keys = {key for (_phase, key) in router._handlers}  # noqa: SLF001
    assert "q#sj" in keys


@pytest.mark.asyncio
async def test_server_jump_mints_confirm_and_broadcasts_as2_as3() -> None:
    for capability in (Capability.AS2, Capability.AS3):
        redis = FakeRedis()
        presence = PresenceService(redis=redis, world_id="blizzard")
        engine = _engine(presence=presence)
        player = _player(10, capability=capability)
        session = memory_session(f"s-{capability.value}", player)
        session.phase = ConnectionPhase.WORLD
        peer = _player(20, capability=capability)
        peer_session = memory_session(f"p-{capability.value}", peer)
        peer_session.phase = ConnectionPhase.WORLD

        await engine.rooms.join(session, 100)
        await engine.rooms.join(peer_session, 100)
        session.outbound.clear()
        peer_session.outbound.clear()

        router = build_world_router()
        deps = HandlerDeps().bind(session, engine, presence)
        ok = await router.dispatch(
            ConnectionPhase.WORLD,
            decode_packet("%xt%q%sj%1%jumpline%"),
            deps,
            session=session,
        )
        assert ok is True
        assert player.jumping is True

        leaving = ServerJumpLeavingPacket(penguin_id=10, room_id=1).encode()
        assert leaving in session.outbound
        assert leaving in peer_session.outbound

        jump_lines = [line for line in session.outbound if line.startswith("%xt%sj%")]
        assert len(jump_lines) == 1
        packet = ServerJumpPacket.model_validate(
            {
                "room_id": 1,
                "jumpline": 1,
                "confirm_token": jump_lines[0].rstrip("%").split("%")[-1],
            }
        )
        assert packet.encode() == jump_lines[0]
        assert packet.jumpline == 1
        assert packet.confirm_token

        consumed = await presence.consume_confirm(10, packet.confirm_token)
        assert consumed is capability
        assert await presence.consume_confirm(10, packet.confirm_token) is None


@pytest.mark.asyncio
async def test_server_jump_non_jumpline_and_silent_without_presence() -> None:
    redis = FakeRedis()
    presence = PresenceService(redis=redis, world_id="blizzard")
    engine = _engine(presence=presence)
    player = _player(1, capability=Capability.AS3)
    session = memory_session("s1", player)
    session.phase = ConnectionPhase.WORLD
    await engine.rooms.join(session, 100)
    session.outbound.clear()

    router = build_world_router()
    ok = await router.dispatch(
        ConnectionPhase.WORLD,
        decode_packet("%xt%q%sj%1%other%"),
        HandlerDeps().bind(session, engine, presence),
        session=session,
    )
    assert ok is True
    jump_lines = [line for line in session.outbound if line.startswith("%xt%sj%1%")]
    assert len(jump_lines) == 1
    assert "%xt%sj%1%0%" in jump_lines[0]

    bare = _engine()
    orphan = _player(2)
    orphan_session = memory_session("s2", orphan)
    orphan_session.phase = ConnectionPhase.WORLD
    silent = await router.dispatch(
        ConnectionPhase.WORLD,
        decode_packet("%xt%q%sj%-1%jumpline%"),
        HandlerDeps().bind(orphan_session, bare),
        session=orphan_session,
    )
    assert silent is True
    assert orphan.jumping is False
    assert orphan_session.outbound == []


@pytest.mark.asyncio
async def test_jump_confirm_handoff_with_friend_jump_target() -> None:
    """Friends jump-target + ``q#sj`` confirm: locate world, mint, consume once."""
    redis = FakeRedis()
    presence_a = PresenceService(redis=redis, world_id="blizzard")
    presence_b = PresenceService(redis=redis, world_id="frostbite")
    registry = RedisWorldRegistry(redis=redis)
    await registry.register("blizzard", "10.0.0.2", 9875, name="Blizzard")
    await registry.register("frostbite", "10.0.0.3", 9876, name="Frostbite")

    await presence_a.join_world(10)
    await presence_b.join_world(20)
    await presence_b.set_place(20, "200")

    store = MemoryFriendStore()
    await store.upsert_edge(10, 20, FriendshipStatus.ACCEPTED)
    await store.upsert_edge(20, 10, FriendshipStatus.ACCEPTED)
    friends = FriendService(store=store, presence=presence_a, registry=registry)

    target = await friends.jump_target(10, 20)
    assert target is not None
    assert target.host == "10.0.0.3"
    assert target.port == 9876
    assert target.world_id == "frostbite"

    engine = WorldEngine(world_id="blizzard", capacity=50, presence=presence_a, friends=friends)
    player = _player(10, capability=Capability.AS3)
    session = memory_session("jumper", player)
    session.phase = ConnectionPhase.WORLD
    await engine.rooms.join(session, 100)
    session.outbound.clear()

    ok = await build_world_router().dispatch(
        ConnectionPhase.WORLD,
        decode_packet("%xt%q%sj%1%jumpline%"),
        HandlerDeps().bind(session, engine, presence_a),
        session=session,
    )
    assert ok is True
    jump_lines = [line for line in session.outbound if line.startswith("%xt%sj%")]
    token = jump_lines[0].rstrip("%").split("%")[-1]

    # Destination world consumes the same Redis confirm (cross-world handoff).
    dest_presence = PresenceService(redis=redis, world_id="frostbite")
    assert await dest_presence.consume_confirm(10, token) is Capability.AS3
    assert await dest_presence.consume_confirm(10, token) is None
