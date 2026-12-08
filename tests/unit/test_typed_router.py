"""Typed PacketRouter: category mounts, enums, body + DecodedPacket."""

from __future__ import annotations

import pytest

from timesio.domain.player import PlayerRuntime
from timesio.domain.session import memory_session
from timesio.domain.world import WorldEngine
from timesio.enums import (
    ConnectionPhase,
    JoinAction,
    MessageAction,
    ModeratorLevel,
    UserAction,
    XtCategory,
    xt_action_key,
)
from timesio.protocol.codec import DecodedPacket, decode_packet
from timesio.protocol.handlers import JoinRoomBody, build_world_router, join_router
from timesio.protocol.router import HandlerDeps, PacketRouter, body_from_packet


def test_body_from_packet_maps_args_in_field_order() -> None:
    pkt = decode_packet("%xt%j%jr%1%5%6%100%")
    body = body_from_packet(JoinRoomBody, pkt)
    assert isinstance(body, JoinRoomBody)
    assert body.x == 5
    assert body.y == 6
    assert body.ext_id == 100


def test_xt_action_key_and_join_resolve() -> None:
    assert xt_action_key(XtCategory.JOIN, JoinAction.JOIN_ROOM) == "j#jr"
    assert xt_action_key(XtCategory.MESSAGE, MessageAction.SEND_MESSAGE) == "m#sm"
    assert join_router.resolve_action(JoinAction.JOIN_ROOM) == "j#jr"
    assert join_router.resolve_action("j#jr") == "j#jr"
    with pytest.raises(TypeError):
        join_router.resolve_action(UserAction.HEARTBEAT)
    with pytest.raises(TypeError):
        join_router.resolve_action(MessageAction.SEND_MESSAGE)


@pytest.mark.asyncio
async def test_typed_join_room_handler_path() -> None:
    engine = WorldEngine(world_id="1", capacity=50)
    player = PlayerRuntime(penguin_id=1, nickname="one")
    session = memory_session("s", player)
    await engine.attach_session(session, player)
    session.phase = ConnectionPhase.WORLD

    router = build_world_router()
    deps = HandlerDeps().bind(session, engine)
    pkt = decode_packet("%xt%j%jr%1%0%0%110%")
    ok = await router.dispatch(ConnectionPhase.WORLD, pkt, deps, session=session)
    assert ok is True
    assert engine.rooms.room_of(1) is engine.rooms.get_by_ext(110)
    assert any(p.startswith("%xt%jr%2%110%") for p in session.outbound)


@pytest.mark.asyncio
async def test_typed_heartbeat_and_invalid_body() -> None:
    session = memory_session("s", PlayerRuntime(penguin_id=1, nickname="one"))
    session.phase = ConnectionPhase.WORLD
    router = build_world_router()
    deps = HandlerDeps().bind(session)

    ok = await router.dispatch(
        ConnectionPhase.WORLD,
        decode_packet("%xt%u%h%9%"),
        deps,
        session=session,
    )
    assert ok is True
    assert "%xt%h%9%" in session.outbound

    bad = await router.dispatch(
        ConnectionPhase.WORLD,
        decode_packet("%xt%j%jr%1%"),
        deps,
        session=session,
    )
    assert bad is False


@pytest.mark.asyncio
async def test_typed_movement_and_emote_handlers() -> None:
    engine = WorldEngine(world_id="1", capacity=50)
    player = PlayerRuntime(penguin_id=1, nickname="one")
    session = memory_session("s", player)
    other = memory_session("o", PlayerRuntime(penguin_id=2, nickname="two"))
    await engine.attach_session(session, player)
    await engine.attach_session(other, other.player)  # type: ignore[arg-type]
    await engine.rooms.join(session, 100)
    await engine.rooms.join(other, 100)
    session.phase = ConnectionPhase.WORLD
    session.outbound.clear()
    other.outbound.clear()

    router = build_world_router()
    deps = HandlerDeps().bind(session, engine)

    ok = await router.dispatch(
        ConnectionPhase.WORLD,
        decode_packet("%xt%u%sp%1%15%25%"),
        deps,
        session=session,
    )
    assert ok is True
    assert player.x == 15 and player.y == 25
    assert "%xt%sp%1%1%15%25%" in session.outbound
    assert "%xt%sp%1%1%15%25%" in other.outbound

    session.outbound.clear()
    other.outbound.clear()
    ok_emote = await router.dispatch(
        ConnectionPhase.WORLD,
        decode_packet("%xt%u%se%1%12%"),
        deps,
        session=session,
    )
    assert ok_emote is True
    assert "%xt%se%1%1%12%" in other.outbound

    # Movement handlers are WORLD-only; pre-js XT is ignored (not dispatched).
    player.x = 15
    player.y = 25
    session.outbound.clear()
    pre = await router.dispatch(
        ConnectionPhase.WORLD_PRE_JS,
        decode_packet("%xt%u%sp%1%1%1%"),
        deps,
        session=session,
    )
    assert pre is True  # early XT ignore path
    assert player.x == 15 and player.y == 25
    assert not any(p.startswith("%xt%sp%1%1%1%1%") for p in session.outbound)


def test_moderator_level_stealth_enum() -> None:
    player = PlayerRuntime(penguin_id=2, nickname="ghost", moderator=ModeratorLevel.STEALTH)
    assert player.stealth is True
    assert player.mascot is False


@pytest.mark.asyncio
async def test_decorator_on_uses_router_default_phases() -> None:
    router = PacketRouter(prefix=XtCategory.USER)
    seen: list[str] = []

    @router.on(UserAction.SEND_POSITION)
    async def move(session: PlayerRuntime) -> None:
        seen.append(session.nickname)

    player = PlayerRuntime(penguin_id=9, nickname="mover")
    assert await router.dispatch(
        ConnectionPhase.WORLD,
        decode_packet("%xt%u%sp%1%2%3%"),
        HandlerDeps().bind(player),
    )
    assert seen == ["mover"]


@pytest.mark.asyncio
async def test_raw_escape_and_class_handler() -> None:
    router = PacketRouter(prefix=XtCategory.JOIN)
    hits: list[str] = []

    @router.on("j#jr", phase=ConnectionPhase.WORLD)
    async def raw_jr(packet: DecodedPacket) -> None:
        hits.append(packet.action or "")

    class JoinServerHandler:
        action = JoinAction.JOIN_SERVER

        async def __call__(self, packet: DecodedPacket, session: PlayerRuntime) -> None:
            del packet
            hits.append(session.nickname)

    router.add_handler(JoinServerHandler(), phases=ConnectionPhase.WORLD)

    player = PlayerRuntime(penguin_id=1, nickname="raw")
    deps = HandlerDeps().bind(player)
    assert await router.dispatch(
        ConnectionPhase.WORLD,
        decode_packet("%xt%j%jr%1%0%0%100%"),
        deps,
    )
    assert await router.dispatch(
        ConnectionPhase.WORLD,
        decode_packet("%xt%j%js%-1%1%tok%"),
        deps,
    )
    assert hits == ["j#jr", "raw"]


@pytest.mark.asyncio
async def test_include_router_mounts_category() -> None:
    root = PacketRouter()
    child = PacketRouter(prefix=XtCategory.USER, phases=(ConnectionPhase.WORLD,))

    @child.on(UserAction.HEARTBEAT)
    async def hb(session: PlayerRuntime) -> None:
        session.nickname = "pong"

    root.include_router(child)
    player = PlayerRuntime(penguin_id=1, nickname="x")
    assert await root.dispatch(
        ConnectionPhase.WORLD,
        decode_packet("%xt%u%h%-1%"),
        HandlerDeps().bind(player),
    )
    assert player.nickname == "pong"
