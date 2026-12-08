"""Stamp book XT handlers: ``st#gps`` / ``st#sse`` / ``st#gmres``."""

from __future__ import annotations

import pytest

from timesio.domain.player import PlayerRuntime
from timesio.domain.session import memory_session
from timesio.domain.stamp import MemoryStampStore, StampCatalogEntry, StampService
from timesio.domain.world import WorldEngine
from timesio.enums import (
    Capability,
    ConnectionPhase,
    StampAction,
    XtCategory,
    xt_action_key,
)
from timesio.protocol.adapters.stamp import stamp_id_tuple
from timesio.protocol.codec import decode_packet
from timesio.protocol.handlers import (
    EarnStampBody,
    GetPlayerStampsBody,
    build_world_router,
    stamp_router,
)
from timesio.protocol.packets import (
    GetPlayerStampsPacket,
    GetRecentlyEarnedStampsPacket,
    StampEarnedPacket,
)
from timesio.protocol.router import HandlerDeps, body_from_packet


def _player(pid: int, **kwargs: object) -> PlayerRuntime:
    kwargs.setdefault("nickname", f"p{pid}")
    return PlayerRuntime(penguin_id=pid, **kwargs)  # type: ignore[arg-type]


def _engine() -> WorldEngine:
    stamps = StampService(store=MemoryStampStore())
    stamps.bind_catalog(
        [
            StampCatalogEntry(id=14, category_id=1, name="easy"),
            StampCatalogEntry(id=22, category_id=1, name="medium"),
            StampCatalogEntry(id=30, category_id=2, name="hard"),
        ]
    )
    return WorldEngine(world_id="1", capacity=50, stamps=stamps)


def test_stamp_action_keys_and_bodies() -> None:
    assert xt_action_key(XtCategory.STAMP, StampAction.GET_PLAYER_STAMPS) == "st#gps"
    assert xt_action_key(XtCategory.STAMP, StampAction.SEND_STAMP_EARNED) == "st#sse"
    assert xt_action_key(XtCategory.STAMP, StampAction.GET_RECENTLY_EARNED) == "st#gmres"

    gps = body_from_packet(GetPlayerStampsBody, decode_packet("%xt%st%gps%-1%7%"))
    assert isinstance(gps, GetPlayerStampsBody)
    assert gps.penguin_id == 7

    earn = body_from_packet(EarnStampBody, decode_packet("%xt%st%sse%-1%14%"))
    assert isinstance(earn, EarnStampBody)
    assert earn.stamp_id == 14


def test_stamp_packets_encode() -> None:
    assert GetPlayerStampsPacket(penguin_id=7).encode() == "%xt%gps%-1%7%%"
    assert (
        GetPlayerStampsPacket(penguin_id=7, stamp_ids=(14, 22)).encode()
        == "%xt%gps%-1%7%14|22%"
    )
    assert StampEarnedPacket(stamp_id=14, room_id=1).encode() == "%xt%aabs%1%14%"
    assert GetRecentlyEarnedStampsPacket().encode() == "%xt%gmres%-1%%"
    assert (
        GetRecentlyEarnedStampsPacket(stamp_ids=(14, 22)).encode()
        == "%xt%gmres%-1%14|22%"
    )


def test_stamp_router_mounts_on_world_router() -> None:
    router = build_world_router()
    assert stamp_router.prefix is XtCategory.STAMP
    keys = {key for (_phase, key) in router._handlers}  # noqa: SLF001
    assert "st#gps" in keys
    assert "st#sse" in keys
    assert "st#gmres" in keys


@pytest.mark.asyncio
async def test_list_earn_recent_as2_as3() -> None:
    for capability in (Capability.AS2, Capability.AS3):
        engine = _engine()
        assert engine.stamps is not None
        player = _player(1, capability=capability)
        session = memory_session(f"s-{capability.value}", player)
        await engine.attach_session(session, player)
        session.phase = ConnectionPhase.WORLD
        router = build_world_router()
        deps = HandlerDeps().bind(session, engine)

        ok = await router.dispatch(
            ConnectionPhase.WORLD,
            decode_packet("%xt%st%gps%-1%1%"),
            deps,
            session=session,
        )
        assert ok
        assert session.outbound[-1] == GetPlayerStampsPacket(
            penguin_id=1,
            stamp_ids=(),
            room_id=-1,
        ).encode()

        session.outbound.clear()
        ok = await router.dispatch(
            ConnectionPhase.WORLD,
            decode_packet("%xt%st%sse%-1%14%"),
            deps,
            session=session,
        )
        assert ok
        assert session.outbound[-1] == StampEarnedPacket(
            stamp_id=14,
            room_id=-1,
        ).encode()

        session.outbound.clear()
        ok = await router.dispatch(
            ConnectionPhase.WORLD,
            decode_packet("%xt%st%sse%-1%22%"),
            deps,
            session=session,
        )
        assert ok
        assert session.outbound[-1] == StampEarnedPacket(stamp_id=22).encode()

        session.outbound.clear()
        ok = await router.dispatch(
            ConnectionPhase.WORLD,
            decode_packet("%xt%st%sse%-1%14%"),
            deps,
            session=session,
        )
        assert ok
        assert session.outbound == []

        session.outbound.clear()
        ok = await router.dispatch(
            ConnectionPhase.WORLD,
            decode_packet("%xt%st%gps%-1%1%"),
            deps,
            session=session,
        )
        assert ok
        owned = await engine.stamps.list_stamp_ids(1)
        assert session.outbound[-1] == GetPlayerStampsPacket(
            penguin_id=1,
            stamp_ids=stamp_id_tuple(owned),
            room_id=-1,
        ).encode()

        session.outbound.clear()
        ok = await router.dispatch(
            ConnectionPhase.WORLD,
            decode_packet("%xt%st%gmres%-1%"),
            deps,
            session=session,
        )
        assert ok
        assert session.outbound[-1] == GetRecentlyEarnedStampsPacket(
            stamp_ids=(14, 22),
            room_id=-1,
        ).encode()

        session.outbound.clear()
        ok = await router.dispatch(
            ConnectionPhase.WORLD,
            decode_packet("%xt%st%gmres%-1%"),
            deps,
            session=session,
        )
        assert ok
        assert session.outbound[-1] == GetRecentlyEarnedStampsPacket(
            stamp_ids=(),
            room_id=-1,
        ).encode()


@pytest.mark.asyncio
async def test_gps_other_player_and_unknown_silent() -> None:
    engine = _engine()
    assert engine.stamps is not None
    await engine.stamps.earn(2, 30)

    owner = _player(1)
    session = memory_session("s", owner)
    await engine.attach_session(session, owner)
    session.phase = ConnectionPhase.WORLD
    router = build_world_router()
    deps = HandlerDeps().bind(session, engine)

    ok = await router.dispatch(
        ConnectionPhase.WORLD,
        decode_packet("%xt%st%gps%-1%2%"),
        deps,
        session=session,
    )
    assert ok
    assert session.outbound[-1] == GetPlayerStampsPacket(
        penguin_id=2,
        stamp_ids=(30,),
        room_id=-1,
    ).encode()

    session.outbound.clear()
    ok = await router.dispatch(
        ConnectionPhase.WORLD,
        decode_packet("%xt%st%sse%-1%99%"),
        deps,
        session=session,
    )
    assert ok
    assert session.outbound == []


@pytest.mark.asyncio
async def test_join_server_sends_stamp_book() -> None:
    engine = _engine()
    assert engine.stamps is not None
    await engine.stamps.earn(7, 14)
    await engine.stamps.earn(7, 22)

    player = _player(7)
    session = memory_session("join", player)
    await engine.attach_session(session, player)
    packets = await engine.join_server(session)
    assert GetPlayerStampsPacket(penguin_id=7, stamp_ids=(14, 22)).encode() in packets
