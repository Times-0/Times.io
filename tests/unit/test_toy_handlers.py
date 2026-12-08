"""Toy bag XT handlers (`t#at` / `t#rt`) — AS2 + AS3."""

from __future__ import annotations

import pytest

from timesio.domain.player import PlayerRuntime
from timesio.domain.session import memory_session
from timesio.domain.toy import MemoryToyStore, ToyService
from timesio.domain.world import WorldEngine
from timesio.enums import Capability, ConnectionPhase, ToyAction, XtCategory, xt_action_key
from timesio.protocol.adapters.toy import parse_toy_id, toy_bag_ids
from timesio.protocol.codec import decode_packet
from timesio.protocol.handlers import AddToyBody, build_world_router, toy_router
from timesio.protocol.packets import AddToyPacket, RemoveToyPacket
from timesio.protocol.router import HandlerDeps, body_from_packet


def _player(pid: int, **kwargs: object) -> PlayerRuntime:
    kwargs.setdefault("nickname", f"p{pid}")
    return PlayerRuntime(penguin_id=pid, **kwargs)  # type: ignore[arg-type]


def _engine(*, bag: dict[int, set[int]] | None = None) -> WorldEngine:
    toys = ToyService(store=MemoryToyStore(bags=bag or {}))
    return WorldEngine(world_id="1", capacity=50, toys=toys)


def test_toy_action_keys_and_bodies() -> None:
    assert xt_action_key(XtCategory.TOY, ToyAction.ADD_TOY) == "t#at"
    assert xt_action_key(XtCategory.TOY, ToyAction.REMOVE_TOY) == "t#rt"

    body = body_from_packet(AddToyBody, decode_packet("%xt%t%at%-1%15007%"))
    assert isinstance(body, AddToyBody)
    assert body.toy_id == 15007

    assert parse_toy_id(("15007",)) == 15007
    assert parse_toy_id(("0",)) is None
    assert parse_toy_id(("bad",)) is None
    assert toy_bag_ids([9, 1, 3]) == (1, 3, 9)


def test_toy_packets_encode() -> None:
    assert AddToyPacket(penguin_id=9, toy_id=15007, room_id=1).encode() == (
        "%xt%at%1%9%15007%"
    )
    assert RemoveToyPacket(penguin_id=9, room_id=1).encode() == "%xt%rt%1%9%"


def test_toy_router_mounts_on_world_router() -> None:
    router = build_world_router()
    assert toy_router.prefix is XtCategory.TOY
    keys = {key for (_phase, key) in router._handlers}  # noqa: SLF001
    assert "t#at" in keys
    assert "t#rt" in keys


@pytest.mark.asyncio
async def test_open_close_broadcast_as2_as3() -> None:
    for capability in (Capability.AS2, Capability.AS3):
        engine = _engine(bag={1: {15007}})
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

        router = build_world_router()
        deps = HandlerDeps().bind(session, engine)
        opened = await router.dispatch(
            ConnectionPhase.WORLD,
            decode_packet("%xt%t%at%1%15007%"),
            deps,
            session=session,
        )
        assert opened is True
        assert player.open_toy_id == 15007
        expected_at = AddToyPacket(
            penguin_id=1,
            toy_id=15007,
            room_id=1,
        ).encode()
        assert expected_at in session.outbound
        assert expected_at in other_session.outbound

        session.outbound.clear()
        other_session.outbound.clear()
        closed = await router.dispatch(
            ConnectionPhase.WORLD,
            decode_packet("%xt%t%rt%1%"),
            HandlerDeps().bind(session, engine),
            session=session,
        )
        assert closed is True
        assert player.open_toy_id is None
        expected_rt = RemoveToyPacket(penguin_id=1, room_id=1).encode()
        assert expected_rt in session.outbound
        assert expected_rt in other_session.outbound


@pytest.mark.asyncio
async def test_open_from_clothing_inventory_and_missing_silent() -> None:
    engine = _engine()
    player = _player(1, inventory={413})
    session = memory_session("s1", player)
    session.phase = ConnectionPhase.WORLD
    await engine.rooms.join(session, 100)
    session.outbound.clear()

    router = build_world_router()
    deps = HandlerDeps().bind(session, engine)
    ok = await router.dispatch(
        ConnectionPhase.WORLD,
        decode_packet("%xt%t%at%1%413%"),
        deps,
        session=session,
    )
    assert ok is True
    assert player.open_toy_id == 413

    session.outbound.clear()
    missing = await router.dispatch(
        ConnectionPhase.WORLD,
        decode_packet("%xt%t%at%1%999%"),
        deps,
        session=session,
    )
    assert missing is True
    assert player.open_toy_id == 413
    assert session.outbound == []


@pytest.mark.asyncio
async def test_join_room_resyncs_open_toys() -> None:
    engine = _engine(bag={1: {15007}})
    holder = _player(1)
    holder_session = memory_session("holder", holder)
    holder_session.phase = ConnectionPhase.WORLD
    await engine.rooms.join(holder_session, 100)

    router = build_world_router()
    await router.dispatch(
        ConnectionPhase.WORLD,
        decode_packet("%xt%t%at%1%15007%"),
        HandlerDeps().bind(holder_session, engine),
        session=holder_session,
    )
    assert holder.open_toy_id == 15007

    joiner = _player(2)
    joiner_session = memory_session("joiner", joiner)
    joiner_session.phase = ConnectionPhase.WORLD
    await router.dispatch(
        ConnectionPhase.WORLD,
        decode_packet("%xt%j%jr%1%0%0%100%"),
        HandlerDeps().bind(joiner_session, engine),
        session=joiner_session,
    )
    expected = AddToyPacket(penguin_id=1, toy_id=15007, room_id=1).encode()
    assert expected in joiner_session.outbound


@pytest.mark.asyncio
async def test_remove_without_open_is_noop() -> None:
    engine = _engine()
    player = _player(1)
    session = memory_session("s1", player)
    session.phase = ConnectionPhase.WORLD
    await engine.rooms.join(session, 100)
    session.outbound.clear()

    router = build_world_router()
    ok = await router.dispatch(
        ConnectionPhase.WORLD,
        decode_packet("%xt%t%rt%1%"),
        HandlerDeps().bind(session, engine),
        session=session,
    )
    assert ok is True
    assert session.outbound == []
