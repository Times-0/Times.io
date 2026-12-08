"""Typed ``z#`` waddle handlers via world router."""

from __future__ import annotations

import pytest

from timesio.domain.player import PlayerRuntime
from timesio.domain.session import memory_session
from timesio.domain.world import WorldEngine
from timesio.enums import ConnectionPhase, MatchPhase, WaddleAction, XtCategory, xt_action_key
from timesio.protocol.codec import decode_packet
from timesio.protocol.handlers import build_world_router, waddle_router
from timesio.protocol.router import HandlerDeps


@pytest.mark.asyncio
async def test_join_leave_and_get_waddle_handlers() -> None:
    engine = WorldEngine(world_id="1", capacity=50)
    assert engine.matches is not None
    a = memory_session("a", PlayerRuntime(penguin_id=1, nickname="one"))
    b = memory_session("b", PlayerRuntime(penguin_id=2, nickname="two"))
    await engine.attach_session(a, a.player)  # type: ignore[arg-type]
    await engine.attach_session(b, b.player)  # type: ignore[arg-type]
    await engine.rooms.join(a, 100)
    await engine.rooms.join(b, 100)
    a.phase = ConnectionPhase.WORLD
    b.phase = ConnectionPhase.WORLD
    a.outbound.clear()
    b.outbound.clear()

    router = build_world_router()
    deps_a = HandlerDeps().bind(a, engine)
    ok = await router.dispatch(
        ConnectionPhase.WORLD,
        decode_packet("%xt%z%jw%1%1%"),
        deps_a,
        session=a,
    )
    assert ok is True
    assert any(p.startswith("%xt%jw%1%1%") for p in a.outbound)
    assert any(p.startswith("%xt%uw%1%1%") for p in a.outbound)

    # Room neighbor sees seat update.
    assert any(p.startswith("%xt%uw%1%1%1%0%") for p in b.outbound)

    a.outbound.clear()
    ok_gw = await router.dispatch(
        ConnectionPhase.WORLD,
        decode_packet("%xt%z%gw%1%1%"),
        deps_a,
        session=a,
    )
    assert ok_gw is True
    assert any(p.startswith("%xt%uw%1%1%1%0%") for p in a.outbound)

    a.outbound.clear()
    b.outbound.clear()
    ok_leave = await router.dispatch(
        ConnectionPhase.WORLD,
        decode_packet("%xt%z%lw%1%"),
        deps_a,
        session=a,
    )
    assert ok_leave is True
    assert any(p.startswith("%xt%lw%1%1%") for p in a.outbound)
    assert a.player is not None and a.player.waddling is False


@pytest.mark.asyncio
async def test_full_waddle_starts_then_moves_via_handlers() -> None:
    engine = WorldEngine(world_id="1", capacity=50)
    a = memory_session("a", PlayerRuntime(penguin_id=1, nickname="one"))
    b = memory_session("b", PlayerRuntime(penguin_id=2, nickname="two"))
    await engine.attach_session(a, a.player)  # type: ignore[arg-type]
    await engine.attach_session(b, b.player)  # type: ignore[arg-type]
    await engine.rooms.join(a, 100)
    await engine.rooms.join(b, 100)
    a.phase = ConnectionPhase.WORLD
    b.phase = ConnectionPhase.WORLD

    router = build_world_router()
    await router.dispatch(
        ConnectionPhase.WORLD,
        decode_packet("%xt%z%jw%1%1%"),
        HandlerDeps().bind(a, engine),
        session=a,
    )
    await router.dispatch(
        ConnectionPhase.WORLD,
        decode_packet("%xt%z%jw%1%1%"),
        HandlerDeps().bind(b, engine),
        session=b,
    )
    assert a.player is not None and a.player.playing is True
    assert any(p.startswith("%xt%sw%") for p in a.outbound)

    a.outbound.clear()
    b.outbound.clear()
    ok_move = await router.dispatch(
        ConnectionPhase.WORLD,
        decode_packet("%xt%z%zm%900%3%"),
        HandlerDeps().bind(a, engine),
        session=a,
    )
    assert ok_move is True
    assert any(p.startswith("%xt%zm%") for p in a.outbound)
    assert any(p.startswith("%xt%zm%") for p in b.outbound)

    ok_gz = await router.dispatch(
        ConnectionPhase.WORLD,
        decode_packet("%xt%z%gz%900%"),
        HandlerDeps().bind(a, engine),
        session=a,
    )
    assert ok_gz is True
    assert any(p.startswith("%xt%gz%") for p in a.outbound)

    match = engine.matches.get(1) if engine.matches else None
    assert match is not None
    assert match.phase is MatchPhase.ACTIVE


def test_waddle_action_enum_resolves() -> None:
    assert xt_action_key(XtCategory.WADDLE, WaddleAction.JOIN_WADDLE) == "z#jw"
    assert waddle_router.resolve_action(WaddleAction.LEAVE_WADDLE) == "z#lw"
    assert waddle_router.resolve_action("z#gw") == "z#gw"
