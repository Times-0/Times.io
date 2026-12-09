"""Find Four Coffee Shop table → active match XT loop (``jt`` → ``jz`` → ``zm``)."""

from __future__ import annotations

import pytest

from timesio.domain.player import PlayerRuntime
from timesio.domain.session import memory_session
from timesio.domain.table import table_game_wire_name
from timesio.domain.world import WorldEngine
from timesio.enums import (
    Capability,
    ConnectionPhase,
    MatchPhase,
    MatchRulesKey,
    WaddleAction,
    XtCategory,
    xt_action_key,
)
from timesio.protocol.codec import decode_packet
from timesio.protocol.handlers import build_world_router, waddle_router
from timesio.protocol.packets import (
    CloseTableGamePacket,
    GameMovePacket,
    GameOverPacket,
    GameStatePacket,
    JoinTableGamePacket,
    JoinTablePacket,
    StartTableGamePacket,
    UpdateTableGamePacket,
    UpdateTablePacket,
)
from timesio.protocol.router import HandlerDeps


def _player(pid: int, *, capability: Capability = Capability.AS3) -> PlayerRuntime:
    return PlayerRuntime(penguin_id=pid, nickname=f"p{pid}", capability=capability)


def test_join_table_game_action_key() -> None:
    assert xt_action_key(XtCategory.WADDLE, WaddleAction.JOIN_TABLE_GAME) == "z#jz"
    assert waddle_router.resolve_action(WaddleAction.JOIN_TABLE_GAME) == "z#jz"
    assert table_game_wire_name(MatchRulesKey.FIND_FOUR.value) == "FindFour"


@pytest.mark.asyncio
@pytest.mark.parametrize("capability", [Capability.AS2, Capability.AS3])
async def test_find_four_table_join_start_move_settle(capability: Capability) -> None:
    engine = WorldEngine(world_id="1", capacity=50)
    assert engine.tables is not None
    a = memory_session("a", _player(1, capability=capability))
    b = memory_session("b", _player(2, capability=capability))
    await engine.attach_session(a, a.player)  # type: ignore[arg-type]
    await engine.attach_session(b, b.player)  # type: ignore[arg-type]
    await engine.rooms.join(a, 110)
    await engine.rooms.join(b, 110)
    a.phase = ConnectionPhase.WORLD
    b.phase = ConnectionPhase.WORLD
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
    assert a.player.playing is False
    table = engine.tables.get(1)
    assert table is not None
    assert table.phase is MatchPhase.LOBBY

    a.outbound.clear()
    b.outbound.clear()
    await router.dispatch(
        ConnectionPhase.WORLD,
        decode_packet("%xt%z%jz%-1%"),
        HandlerDeps().bind(a, engine),
        session=a,
    )
    assert JoinTableGamePacket(seat_index=0).encode() in a.outbound
    assert UpdateTableGamePacket(seat_index=0, nickname="p1").encode() in a.outbound
    assert UpdateTableGamePacket(seat_index=0, nickname="p1").encode() in b.outbound
    assert a.player.playing is True
    assert table.phase is MatchPhase.READY
    assert table.active_match is None

    a.outbound.clear()
    b.outbound.clear()
    await router.dispatch(
        ConnectionPhase.WORLD,
        decode_packet("%xt%z%jz%-1%"),
        HandlerDeps().bind(b, engine),
        session=b,
    )
    assert JoinTableGamePacket(seat_index=1).encode() in b.outbound
    assert StartTableGamePacket(game_name="FindFour").encode() in a.outbound
    assert StartTableGamePacket(game_name="FindFour").encode() in b.outbound
    assert table.active_match is not None
    assert table.active_match.phase is MatchPhase.ACTIVE
    assert table.phase is MatchPhase.ACTIVE

    a.outbound.clear()
    b.outbound.clear()
    ok_gz = await router.dispatch(
        ConnectionPhase.WORLD,
        decode_packet("%xt%z%gz%-1%"),
        HandlerDeps().bind(a, engine),
        session=a,
    )
    assert ok_gz is True
    assert any(p.startswith("%xt%gz%") for p in a.outbound)

    a.outbound.clear()
    b.outbound.clear()
    # Vertical win in column 0 for seat 0: drop four chips with opponent answering col 1.
    for _ in range(3):
        await router.dispatch(
            ConnectionPhase.WORLD,
            decode_packet("%xt%z%zm%-1%0%"),
            HandlerDeps().bind(a, engine),
            session=a,
        )
        await router.dispatch(
            ConnectionPhase.WORLD,
            decode_packet("%xt%z%zm%-1%1%"),
            HandlerDeps().bind(b, engine),
            session=b,
        )

    a.outbound.clear()
    b.outbound.clear()
    await router.dispatch(
        ConnectionPhase.WORLD,
        decode_packet("%xt%z%zm%-1%0%"),
        HandlerDeps().bind(a, engine),
        session=a,
    )
    # Outbound Find Four move is seat + col + row (Timeline / Houdini shape).
    assert any(p.startswith("%xt%zm%") for p in a.outbound)
    assert any(p.startswith("%xt%zm%") for p in b.outbound)
    assert GameOverPacket(room_id=2, coins=10).encode() in a.outbound
    assert GameOverPacket(room_id=2, coins=5).encode() in b.outbound
    assert await engine.economy.balance(1) == 10
    assert await engine.economy.balance(2) == 5
    assert a.player.table_id is None
    assert b.player.table_id is None
    assert a.player.playing is False
    assert table.active_match is None
    assert table.occupied_count == 0


@pytest.mark.asyncio
async def test_find_four_mid_match_leave_forfeits() -> None:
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
    router = build_world_router()

    for session in (a, b):
        await router.dispatch(
            ConnectionPhase.WORLD,
            decode_packet("%xt%a%jt%2%1%"),
            HandlerDeps().bind(session, engine),
            session=session,
        )
        await router.dispatch(
            ConnectionPhase.WORLD,
            decode_packet("%xt%z%jz%-1%"),
            HandlerDeps().bind(session, engine),
            session=session,
        )

    table = engine.tables.get(1)
    assert table is not None and table.active_match is not None

    a.outbound.clear()
    b.outbound.clear()
    await router.dispatch(
        ConnectionPhase.WORLD,
        decode_packet("%xt%a%lt%2%"),
        HandlerDeps().bind(a, engine),
        session=a,
    )
    assert CloseTableGamePacket(nickname="p1").encode() in b.outbound
    # Forfeit: leaver scores 0 → 0 coins; winner 100 → 10.
    assert GameOverPacket(room_id=2, coins=0).encode() in a.outbound
    assert GameOverPacket(room_id=2, coins=10).encode() in b.outbound
    assert a.player is not None and a.player.table_id is None
    assert b.player is not None and b.player.table_id is None
    assert table.active_match is None
    assert UpdateTablePacket(room_id=2, table_id=1, player_count=0).encode() in b.outbound


@pytest.mark.asyncio
async def test_single_jz_does_not_start_until_second() -> None:
    engine = WorldEngine(world_id="1", capacity=50)
    assert engine.tables is not None
    a = memory_session("a", _player(1))
    b = memory_session("b", _player(2))
    await engine.attach_session(a, a.player)  # type: ignore[arg-type]
    await engine.attach_session(b, b.player)  # type: ignore[arg-type]
    await engine.rooms.join(a, 110)
    await engine.rooms.join(b, 110)

    await engine.tables.join_table(a, 1)
    await engine.tables.join_table(b, 1)
    a.outbound.clear()
    result = await engine.tables.join_table_game(a)
    assert not isinstance(result, type(None))
    from timesio.errors import MatchError

    assert not isinstance(result, MatchError)
    assert result.started is False
    assert StartTableGamePacket(game_name="FindFour").encode() not in a.outbound
    assert engine.tables.get(1) is not None
    assert engine.tables.get(1).active_match is None


def test_table_game_packets_encode() -> None:
    assert JoinTableGamePacket(seat_index=0).encode() == "%xt%jz%0%"
    assert UpdateTableGamePacket(seat_index=1, nickname="Hero").encode() == "%xt%uz%1%Hero%"
    assert StartTableGamePacket(game_name="FindFour").encode() == "%xt%sz%FindFour%"
    assert StartTableGamePacket(game_name="").encode() == "%xt%sz%"
    assert CloseTableGamePacket(nickname="Hero").encode() == "%xt%cz%Hero%"
    assert (
        GameMovePacket(room_id=2, seat_index=0, move=(3, 5)).encode() == "%xt%zm%2%0%3%5%"
    )
    assert JoinTablePacket(room_id=2, table_id=1, seat=1).encode() == "%xt%jt%2%1%1%"
    assert GameStatePacket(room_id=2, state=(0, -1, "0,0")).encode() == "%xt%gz%2%0%-1%0,0%"
