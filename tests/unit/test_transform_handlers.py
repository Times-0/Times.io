"""Typed ``pt#spts`` avatar transform handlers — AS2 + AS3."""

from __future__ import annotations

import pytest

from timesio.domain.player import PlayerRuntime
from timesio.domain.session import memory_session
from timesio.domain.transform import MemoryTransformStore, TransformService
from timesio.domain.world import WorldEngine
from timesio.enums import (
    Capability,
    ConnectionPhase,
    TransformAction,
    XtCategory,
    xt_action_key,
)
from timesio.errors import WireError
from timesio.protocol.codec import decode_packet
from timesio.protocol.handlers import (
    SetPlayerTransformationBody,
    build_world_router,
    transform_router,
)
from timesio.protocol.packets import SetPlayerTransformationPacket
from timesio.protocol.router import HandlerDeps, body_from_packet


def _player(pid: int, **kwargs: object) -> PlayerRuntime:
    kwargs.setdefault("nickname", f"p{pid}")
    return PlayerRuntime(penguin_id=pid, **kwargs)  # type: ignore[arg-type]


def _engine(*, cooldown: float = 0.0) -> WorldEngine:
    transform = TransformService(
        store=MemoryTransformStore(),
        cooldown_seconds=cooldown,
    )
    return WorldEngine(world_id="1", capacity=50, transform=transform)


def test_transform_action_keys_and_bodies() -> None:
    assert xt_action_key(
        XtCategory.TRANSFORM,
        TransformAction.SET_PLAYER_TRANSFORMATION,
    ) == "pt#spts"
    assert transform_router.resolve_action(TransformAction.SET_PLAYER_TRANSFORMATION) == (
        "pt#spts"
    )
    assert XtCategory.TRANSFORM.value == "pt"

    body = body_from_packet(
        SetPlayerTransformationBody,
        decode_packet("%xt%pt%spts%-1%15%"),
    )
    assert body == SetPlayerTransformationBody(avatar_id=15)


def test_transform_router_mounts_on_world_router() -> None:
    router = build_world_router()
    assert transform_router.prefix is XtCategory.TRANSFORM
    keys = {key for (_phase, key) in router._handlers}  # noqa: SLF001
    assert "pt#spts" in keys


@pytest.mark.asyncio
async def test_set_transform_broadcast_as2_and_as3() -> None:
    router = build_world_router()
    for capability in (Capability.AS2, Capability.AS3):
        engine = _engine()
        player = _player(1, capability=capability)
        session = memory_session(f"s-{capability.value}", player)
        session.phase = ConnectionPhase.WORLD
        other = _player(2, capability=capability)
        other_session = memory_session(f"o-{capability.value}", other)
        other_session.phase = ConnectionPhase.WORLD

        await engine.rooms.join(session, 100)
        await engine.rooms.join(other_session, 100)
        session.outbound.clear()
        other_session.outbound.clear()

        ok = await router.dispatch(
            ConnectionPhase.WORLD,
            decode_packet("%xt%pt%spts%1%15%"),
            HandlerDeps().bind(session, engine),
            session=session,
        )
        assert ok is True
        assert player.avatar == 15
        expected = SetPlayerTransformationPacket(
            penguin_id=1,
            avatar_id=15,
            room_id=1,
        ).encode()
        assert expected in session.outbound
        assert expected in other_session.outbound


@pytest.mark.asyncio
async def test_set_transform_clears_to_default() -> None:
    engine = _engine()
    player = _player(1, avatar=15)
    session = memory_session("s1", player)
    session.phase = ConnectionPhase.WORLD
    await engine.rooms.join(session, 100)
    session.outbound.clear()

    router = build_world_router()
    ok = await router.dispatch(
        ConnectionPhase.WORLD,
        decode_packet("%xt%pt%spts%1%0%"),
        HandlerDeps().bind(session, engine),
        session=session,
    )
    assert ok is True
    assert player.avatar == 0
    assert (
        SetPlayerTransformationPacket(penguin_id=1, avatar_id=0, room_id=1).encode()
        in session.outbound
    )


@pytest.mark.asyncio
async def test_set_transform_cooldown_sends_busy() -> None:
    engine = _engine(cooldown=1.0)
    player = _player(1)
    session = memory_session("s1", player)
    session.phase = ConnectionPhase.WORLD
    await engine.rooms.join(session, 100)
    session.outbound.clear()

    router = build_world_router()
    deps = HandlerDeps().bind(session, engine)
    first = await router.dispatch(
        ConnectionPhase.WORLD,
        decode_packet("%xt%pt%spts%1%12%"),
        deps,
        session=session,
    )
    assert first is True
    assert player.avatar == 12

    session.outbound.clear()
    second = await router.dispatch(
        ConnectionPhase.WORLD,
        decode_packet("%xt%pt%spts%1%13%"),
        deps,
        session=session,
    )
    assert second is True
    assert player.avatar == 12
    assert WireError.BUSY.as_packet(room_id=1).encode() in session.outbound


@pytest.mark.asyncio
async def test_set_transform_without_room_writes_to_session() -> None:
    engine = _engine()
    player = _player(1)
    session = memory_session("s1", player)
    session.phase = ConnectionPhase.WORLD

    router = build_world_router()
    ok = await router.dispatch(
        ConnectionPhase.WORLD,
        decode_packet("%xt%pt%spts%-1%7%"),
        HandlerDeps().bind(session, engine),
        session=session,
    )
    assert ok is True
    assert player.avatar == 7
    assert (
        SetPlayerTransformationPacket(penguin_id=1, avatar_id=7, room_id=-1).encode()
        in session.outbound
    )
