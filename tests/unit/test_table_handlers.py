"""Typed ``a#`` table seat handlers — AS2 + AS3."""

from __future__ import annotations

import pytest

from timesio.domain.player import PlayerRuntime
from timesio.domain.session import memory_session
from timesio.domain.world import WorldEngine
from timesio.enums import (
    Capability,
    ConnectionPhase,
    MatchFailureKind,
    TableAction,
    XtCategory,
    xt_action_key,
)
from timesio.errors import MatchError
from timesio.protocol.codec import decode_packet
from timesio.protocol.handlers import JoinTableBody, build_world_router, table_router
from timesio.protocol.packets import (
    GetTablesPacket,
    JoinTablePacket,
    LeaveTablePacket,
    UpdateTablePacket,
)
from timesio.protocol.router import HandlerDeps, body_from_packet


def _player(pid: int, **kwargs: object) -> PlayerRuntime:
    kwargs.setdefault("nickname", f"p{pid}")
    return PlayerRuntime(penguin_id=pid, **kwargs)  # type: ignore[arg-type]


def test_table_action_keys_and_body() -> None:
    assert xt_action_key(XtCategory.TABLE, TableAction.JOIN_TABLE) == "a#jt"
    assert xt_action_key(XtCategory.TABLE, TableAction.LEAVE_TABLE) == "a#lt"
    assert xt_action_key(XtCategory.TABLE, TableAction.GET_TABLES) == "a#gt"
    assert table_router.resolve_action(TableAction.JOIN_TABLE) == "a#jt"
    assert table_router.resolve_action("a#lt") == "a#lt"
    assert XtCategory.TABLE.value == "a"

    packet = decode_packet("%xt%a%jt%2%1%")
    body = body_from_packet(JoinTableBody, packet)
    assert body == JoinTableBody(table_id=1)


@pytest.mark.asyncio
async def test_join_leave_and_get_table_handlers_as2_and_as3() -> None:
    router = build_world_router()
    for capability in (Capability.AS2, Capability.AS3):
        engine = WorldEngine(world_id="1", capacity=50)
        assert engine.tables is not None
        session = memory_session(
            f"s-{capability.value}",
            _player(10 + (0 if capability is Capability.AS2 else 1), capability=capability),
        )
        neighbor = memory_session(
            f"n-{capability.value}",
            _player(20 + (0 if capability is Capability.AS2 else 1), capability=capability),
        )
        await engine.attach_session(session, session.player)  # type: ignore[arg-type]
        await engine.attach_session(neighbor, neighbor.player)  # type: ignore[arg-type]
        await engine.rooms.join(session, 110)
        await engine.rooms.join(neighbor, 110)
        session.phase = ConnectionPhase.WORLD
        neighbor.phase = ConnectionPhase.WORLD
        session.outbound.clear()
        neighbor.outbound.clear()

        ok = await router.dispatch(
            ConnectionPhase.WORLD,
            decode_packet("%xt%a%jt%2%1%"),
            HandlerDeps().bind(session, engine),
            session=session,
        )
        assert ok is True
        assert session.player is not None
        assert session.player.table_id == 1
        assert JoinTablePacket(room_id=2, table_id=1, seat=1).encode() in session.outbound
        assert UpdateTablePacket(room_id=2, table_id=1, player_count=1).encode() in session.outbound
        assert any(p.startswith("%xt%ut%2%1%1%") for p in neighbor.outbound)

        session.outbound.clear()
        ok_gt = await router.dispatch(
            ConnectionPhase.WORLD,
            decode_packet("%xt%a%gt%2%"),
            HandlerDeps().bind(session, engine),
            session=session,
        )
        assert ok_gt is True
        nick = session.player.nickname
        expected_gt = GetTablesPacket(
            room_id=2,
            entries=(f"1|{nick}", "2|"),
        ).encode()
        assert expected_gt in session.outbound

        session.outbound.clear()
        neighbor.outbound.clear()
        ok_leave = await router.dispatch(
            ConnectionPhase.WORLD,
            decode_packet("%xt%a%lt%2%"),
            HandlerDeps().bind(session, engine),
            session=session,
        )
        assert ok_leave is True
        assert LeaveTablePacket(room_id=2).encode() in session.outbound
        assert session.player.table_id is None
        assert any(p.startswith("%xt%ut%2%1%0%") for p in neighbor.outbound)


@pytest.mark.asyncio
async def test_join_table_fills_second_seat_and_rejects_third() -> None:
    engine = WorldEngine(world_id="1", capacity=50)
    assert engine.tables is not None
    a = memory_session("a", _player(1, capability=Capability.AS2))
    b = memory_session("b", _player(2, capability=Capability.AS3))
    c = memory_session("c", _player(3, capability=Capability.AS3))
    for session in (a, b, c):
        await engine.attach_session(session, session.player)  # type: ignore[arg-type]
        await engine.rooms.join(session, 110)
        session.phase = ConnectionPhase.WORLD
        session.outbound.clear()

    router = build_world_router()
    await router.dispatch(
        ConnectionPhase.WORLD,
        decode_packet("%xt%a%jt%2%1%"),
        HandlerDeps().bind(a, engine),
        session=a,
    )
    await router.dispatch(
        ConnectionPhase.WORLD,
        decode_packet("%xt%a%jt%2%1%"),
        HandlerDeps().bind(b, engine),
        session=b,
    )
    assert a.player is not None and a.player.table_id == 1
    assert b.player is not None and b.player.table_id == 1
    assert JoinTablePacket(room_id=2, table_id=1, seat=2).encode() in b.outbound

    c.outbound.clear()
    ok = await router.dispatch(
        ConnectionPhase.WORLD,
        decode_packet("%xt%a%jt%2%1%"),
        HandlerDeps().bind(c, engine),
        session=c,
    )
    assert ok is True
    assert c.player is not None and c.player.table_id is None
    assert any(p.startswith("%xt%e%") and p.endswith("%210%") for p in c.outbound)


@pytest.mark.asyncio
async def test_join_table_unknown_and_wrong_room() -> None:
    engine = WorldEngine(world_id="1", capacity=50)
    assert engine.tables is not None
    session = memory_session("s", _player(1))
    await engine.attach_session(session, session.player)  # type: ignore[arg-type]
    await engine.rooms.join(session, 100)  # town — no seeded tables
    session.phase = ConnectionPhase.WORLD

    unknown = await engine.tables.join_table(session, 99)
    assert isinstance(unknown, MatchError)
    assert unknown.kind is MatchFailureKind.UNKNOWN_TABLE

    wrong = await engine.tables.join_table(session, 1)
    assert isinstance(wrong, MatchError)
    assert wrong.kind is MatchFailureKind.WRONG_ROOM


@pytest.mark.asyncio
async def test_room_join_leaves_table_seat() -> None:
    engine = WorldEngine(world_id="1", capacity=50)
    assert engine.tables is not None
    session = memory_session("s", _player(1))
    await engine.attach_session(session, session.player)  # type: ignore[arg-type]
    await engine.rooms.join(session, 110)
    session.phase = ConnectionPhase.WORLD

    router = build_world_router()
    await router.dispatch(
        ConnectionPhase.WORLD,
        decode_packet("%xt%a%jt%2%1%"),
        HandlerDeps().bind(session, engine),
        session=session,
    )
    assert session.player is not None and session.player.table_id == 1

    session.outbound.clear()
    ok = await router.dispatch(
        ConnectionPhase.WORLD,
        decode_packet("%xt%j%jr%2%0%0%100%"),
        HandlerDeps().bind(session, engine),
        session=session,
    )
    assert ok is True
    assert session.player.table_id is None
    assert any(p.startswith("%xt%lt%") for p in session.outbound)


@pytest.mark.asyncio
async def test_disconnect_clears_table_seat() -> None:
    engine = WorldEngine(world_id="1", capacity=50)
    assert engine.tables is not None
    a = memory_session("a", _player(1))
    b = memory_session("b", _player(2))
    await engine.attach_session(a, a.player)  # type: ignore[arg-type]
    await engine.attach_session(b, b.player)  # type: ignore[arg-type]
    await engine.rooms.join(a, 110)
    await engine.rooms.join(b, 110)
    a.phase = ConnectionPhase.WORLD
    b.phase = ConnectionPhase.WORLD

    await engine.tables.join_table(a, 1)
    assert a.player is not None and a.player.table_id == 1
    b.outbound.clear()
    await engine.disconnect(a)
    assert engine.tables.table_of(1) is None
    assert any(p.startswith("%xt%ut%2%1%0%") for p in b.outbound)
