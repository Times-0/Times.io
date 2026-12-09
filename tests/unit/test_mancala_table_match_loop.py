"""Mancala Book Room table → active match XT loop (``jt`` → ``jz`` → ``zm``).

Clean-room: Timeline table joinGame / leaveGame + Club Penguin wiki Book Room
Mancala as primary; MIT Houdini ``RoomTable`` / ``MancalaLogic`` secondary
(``sz`` name, ``zm`` pit + ``c``/``f`` flag, settle ÷10). No GPL Timeline source.
"""

from __future__ import annotations

import pytest

from timesio.domain.match_rules.mancala import (
    MANCALA_BOARD_SIZE,
    MANCALA_STORE_SEAT_ONE,
    MANCALA_STORE_SEAT_ZERO,
)
from timesio.domain.player import PlayerRuntime
from timesio.domain.session import memory_session
from timesio.domain.table import table_game_wire_name
from timesio.domain.world import WorldEngine
from timesio.enums import (
    Capability,
    ConnectionPhase,
    MancalaMoveFlag,
    MatchPhase,
    MatchRulesKey,
)
from timesio.errors import MatchError
from timesio.protocol.codec import decode_packet
from timesio.protocol.handlers import build_world_router
from timesio.protocol.packets import (
    CloseTableGamePacket,
    GameMovePacket,
    GameOverPacket,
    JoinTableGamePacket,
    StartTableGamePacket,
    UpdateTableGamePacket,
    UpdateTablePacket,
)
from timesio.protocol.router import HandlerDeps

BOOK_ROOM_EXT = 111
BOOK_ROOM_INTERNAL = 111
MANCALA_TABLE_ID = 100


def _player(pid: int, *, capability: Capability = Capability.AS3) -> PlayerRuntime:
    return PlayerRuntime(penguin_id=pid, nickname=f"p{pid}", capability=capability)


def test_mancala_table_game_wire_name() -> None:
    assert table_game_wire_name(MatchRulesKey.MANCALA.value) == "Mancala"
    assert StartTableGamePacket(game_name="Mancala").encode() == "%xt%sz%Mancala%"
    assert (
        GameMovePacket(room_id=BOOK_ROOM_INTERNAL, seat_index=0, move=(2, "f")).encode()
        == "%xt%zm%111%0%2%f%"
    )
    assert (
        GameMovePacket(room_id=BOOK_ROOM_INTERNAL, seat_index=0, move=(3, "c")).encode()
        == "%xt%zm%111%0%3%c%"
    )
    assert (
        GameMovePacket(room_id=BOOK_ROOM_INTERNAL, seat_index=0, move=(0, "")).encode()
        == "%xt%zm%111%0%0%%"
    )


@pytest.mark.asyncio
@pytest.mark.parametrize("capability", [Capability.AS2, Capability.AS3])
async def test_mancala_table_join_start_move_settle(capability: Capability) -> None:
    engine = WorldEngine(world_id="1", capacity=50)
    assert engine.tables is not None
    a = memory_session("a", _player(1, capability=capability))
    b = memory_session("b", _player(2, capability=capability))
    await engine.attach_session(a, a.player)  # type: ignore[arg-type]
    await engine.attach_session(b, b.player)  # type: ignore[arg-type]
    await engine.rooms.join(a, BOOK_ROOM_EXT)
    await engine.rooms.join(b, BOOK_ROOM_EXT)
    a.phase = ConnectionPhase.WORLD
    b.phase = ConnectionPhase.WORLD
    router = build_world_router()

    join_wire = f"%xt%a%jt%{BOOK_ROOM_INTERNAL}%{MANCALA_TABLE_ID}%"
    await router.dispatch(
        ConnectionPhase.WORLD,
        decode_packet(join_wire),
        HandlerDeps().bind(a, engine),
        session=a,
    )
    await router.dispatch(
        ConnectionPhase.WORLD,
        decode_packet(join_wire),
        HandlerDeps().bind(b, engine),
        session=b,
    )
    assert a.player is not None and a.player.table_id == MANCALA_TABLE_ID
    assert b.player is not None and b.player.table_id == MANCALA_TABLE_ID
    assert a.player.playing is False
    table = engine.tables.get(MANCALA_TABLE_ID)
    assert table is not None
    assert table.definition.rules_key == MatchRulesKey.MANCALA.value
    assert table.phase is MatchPhase.LOBBY
    # Stay in Book Room — table path has no arena transfer.
    assert a.player.room_id == BOOK_ROOM_INTERNAL
    assert b.player.room_id == BOOK_ROOM_INTERNAL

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
    assert StartTableGamePacket(game_name="Mancala").encode() in a.outbound
    assert StartTableGamePacket(game_name="Mancala").encode() in b.outbound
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
    assert any(",".join(["4"] * 6 + ["0"] + ["4"] * 6 + ["0"]) in p for p in a.outbound) or any(
        p.count(",") >= 13 for p in a.outbound
    )

    # Near-end board: one pit left for seat 0 → win settle via ``z#zm``.
    match = table.active_match
    assert match is not None and match.state is not None
    board = match.state["board"]
    assert isinstance(board, list)
    for pit in range(MANCALA_BOARD_SIZE):
        board[pit] = 0
    board[5] = 1
    board[MANCALA_STORE_SEAT_ZERO] = 30
    board[MANCALA_STORE_SEAT_ONE] = 10
    board[7] = 5
    board[8] = 5
    board[9] = 7
    match.state["turn"] = 0
    match.state["_payload"] = match.rules.wire_state(match.state)

    a.outbound.clear()
    b.outbound.clear()
    await router.dispatch(
        ConnectionPhase.WORLD,
        decode_packet("%xt%z%zm%-1%5%"),
        HandlerDeps().bind(a, engine),
        session=a,
    )
    # Outbound Mancala move is seat + pit + flag (empty / c / f).
    assert (
        GameMovePacket(
            room_id=BOOK_ROOM_INTERNAL,
            seat_index=0,
            move=(5, MancalaMoveFlag.FREE_TURN.value),
        ).encode()
        in a.outbound
    )
    assert GameOverPacket(room_id=BOOK_ROOM_INTERNAL, coins=10).encode() in a.outbound
    assert GameOverPacket(room_id=BOOK_ROOM_INTERNAL, coins=5).encode() in b.outbound
    assert await engine.economy.balance(1) == 10
    assert await engine.economy.balance(2) == 5
    assert a.player.table_id is None
    assert b.player.table_id is None
    assert a.player.playing is False
    assert table.active_match is None
    assert table.occupied_count == 0
    assert a.player.room_id == BOOK_ROOM_INTERNAL


@pytest.mark.asyncio
async def test_mancala_mid_match_leave_forfeits() -> None:
    engine = WorldEngine(world_id="1", capacity=50)
    assert engine.tables is not None
    a = memory_session("a", _player(1))
    b = memory_session("b", _player(2))
    await engine.attach_session(a, a.player)  # type: ignore[arg-type]
    await engine.attach_session(b, b.player)  # type: ignore[arg-type]
    await engine.rooms.join(a, BOOK_ROOM_EXT)
    await engine.rooms.join(b, BOOK_ROOM_EXT)
    a.phase = ConnectionPhase.WORLD
    b.phase = ConnectionPhase.WORLD
    router = build_world_router()

    join_wire = f"%xt%a%jt%{BOOK_ROOM_INTERNAL}%{MANCALA_TABLE_ID}%"
    for session in (a, b):
        await router.dispatch(
            ConnectionPhase.WORLD,
            decode_packet(join_wire),
            HandlerDeps().bind(session, engine),
            session=session,
        )
        await router.dispatch(
            ConnectionPhase.WORLD,
            decode_packet("%xt%z%jz%-1%"),
            HandlerDeps().bind(session, engine),
            session=session,
        )

    table = engine.tables.get(MANCALA_TABLE_ID)
    assert table is not None and table.active_match is not None

    a.outbound.clear()
    b.outbound.clear()
    await router.dispatch(
        ConnectionPhase.WORLD,
        decode_packet(f"%xt%a%lt%{BOOK_ROOM_INTERNAL}%"),
        HandlerDeps().bind(a, engine),
        session=a,
    )
    assert CloseTableGamePacket(nickname="p1").encode() in b.outbound
    # Forfeit: leaver scores 0 → 0 coins; winner 100 → 10.
    assert GameOverPacket(room_id=BOOK_ROOM_INTERNAL, coins=0).encode() in a.outbound
    assert GameOverPacket(room_id=BOOK_ROOM_INTERNAL, coins=10).encode() in b.outbound
    assert a.player is not None and a.player.table_id is None
    assert b.player is not None and b.player.table_id is None
    assert table.active_match is None
    assert (
        UpdateTablePacket(
            room_id=BOOK_ROOM_INTERNAL,
            table_id=MANCALA_TABLE_ID,
            player_count=0,
        ).encode()
        in b.outbound
    )


@pytest.mark.asyncio
async def test_mancala_single_jz_does_not_start_until_second() -> None:
    engine = WorldEngine(world_id="1", capacity=50)
    assert engine.tables is not None
    a = memory_session("a", _player(1))
    b = memory_session("b", _player(2))
    await engine.attach_session(a, a.player)  # type: ignore[arg-type]
    await engine.attach_session(b, b.player)  # type: ignore[arg-type]
    await engine.rooms.join(a, BOOK_ROOM_EXT)
    await engine.rooms.join(b, BOOK_ROOM_EXT)

    await engine.tables.join_table(a, MANCALA_TABLE_ID)
    await engine.tables.join_table(b, MANCALA_TABLE_ID)
    a.outbound.clear()
    result = await engine.tables.join_table_game(a)
    assert not isinstance(result, MatchError)
    assert result.started is False
    assert StartTableGamePacket(game_name="Mancala").encode() not in a.outbound
    table = engine.tables.get(MANCALA_TABLE_ID)
    assert table is not None
    assert table.active_match is None


@pytest.mark.asyncio
async def test_mancala_free_turn_flag_on_wire() -> None:
    """Seat 0 pit 2 lands in store → ``zm`` carries ``f``; turn stays seat 0."""
    engine = WorldEngine(world_id="1", capacity=50)
    assert engine.tables is not None
    a = memory_session("a", _player(1))
    b = memory_session("b", _player(2))
    await engine.attach_session(a, a.player)  # type: ignore[arg-type]
    await engine.attach_session(b, b.player)  # type: ignore[arg-type]
    await engine.rooms.join(a, BOOK_ROOM_EXT)
    await engine.rooms.join(b, BOOK_ROOM_EXT)

    await engine.tables.join_table(a, MANCALA_TABLE_ID)
    await engine.tables.join_table(b, MANCALA_TABLE_ID)
    await engine.tables.join_table_game(a)
    await engine.tables.join_table_game(b)
    table = engine.tables.get(MANCALA_TABLE_ID)
    assert table is not None and table.active_match is not None

    a.outbound.clear()
    b.outbound.clear()
    result = await engine.tables.apply_move(a, "2")
    assert not isinstance(result, MatchError)
    assert result.input.finished is False
    flag = MancalaMoveFlag.FREE_TURN.value
    expected = GameMovePacket(
        room_id=BOOK_ROOM_INTERNAL,
        seat_index=0,
        move=(2, flag),
    ).encode()
    assert expected in a.outbound
    assert expected in b.outbound
    assert table.active_match.state["turn"] == 0
