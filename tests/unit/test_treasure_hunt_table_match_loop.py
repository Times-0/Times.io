"""Treasure Hunt Cove table → active match XT loop (``jt`` → ``jz`` → ``zm``).

Clean-room: Timeline table joinGame / leaveGame + Club Penguin wiki Cove
Treasure Hunt as primary; MIT Houdini ``TreasureHuntLogic`` / ``RoomTable``
secondary (``sz`` name, multi-token ``zm``, shared pot settle ÷10). No GPL
Timeline source.
"""

from __future__ import annotations

import pytest

from timesio.domain.match_rules.treasure_hunt import (
    COVE_EXT_ID,
    TREASURE_HUNT_MAP_SIZE,
    TREASURE_HUNT_SCORE_MULTIPLIER,
)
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
from timesio.errors import MatchError
from timesio.protocol.codec import decode_packet
from timesio.protocol.handlers import build_world_router, waddle_router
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

COVE_INTERNAL = COVE_EXT_ID
TREASURE_HUNT_TABLE_ID = 300


def _player(pid: int, *, capability: Capability = Capability.AS3) -> PlayerRuntime:
    return PlayerRuntime(penguin_id=pid, nickname=f"p{pid}", capability=capability)


def test_treasure_hunt_table_game_wire_name() -> None:
    assert xt_action_key(XtCategory.WADDLE, WaddleAction.JOIN_TABLE_GAME) == "z#jz"
    assert waddle_router.resolve_action(WaddleAction.JOIN_TABLE_GAME) == "z#jz"
    assert table_game_wire_name(MatchRulesKey.TREASURE_HUNT.value) == "TreasureHunt"
    assert StartTableGamePacket(game_name="TreasureHunt").encode() == ("%xt%sz%TreasureHunt%")
    assert (
        GameMovePacket(
            room_id=COVE_INTERNAL,
            seat_index=0,
            move=("rightbutton0_mc", "right", 0),
        ).encode()
        == "%xt%zm%422%0%rightbutton0_mc%right%0%"
    )


@pytest.mark.asyncio
@pytest.mark.parametrize("capability", [Capability.AS2, Capability.AS3])
async def test_treasure_hunt_table_join_start_move_settle(
    capability: Capability,
) -> None:
    engine = WorldEngine(world_id="1", capacity=50)
    assert engine.tables is not None
    a = memory_session("a", _player(1, capability=capability))
    b = memory_session("b", _player(2, capability=capability))
    await engine.attach_session(a, a.player)  # type: ignore[arg-type]
    await engine.attach_session(b, b.player)  # type: ignore[arg-type]
    await engine.rooms.join(a, COVE_EXT_ID)
    await engine.rooms.join(b, COVE_EXT_ID)
    a.phase = ConnectionPhase.WORLD
    b.phase = ConnectionPhase.WORLD
    router = build_world_router()

    join_wire = f"%xt%a%jt%{COVE_INTERNAL}%{TREASURE_HUNT_TABLE_ID}%"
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
    assert a.player is not None and a.player.table_id == TREASURE_HUNT_TABLE_ID
    assert b.player is not None and b.player.table_id == TREASURE_HUNT_TABLE_ID
    assert a.player.playing is False
    table = engine.tables.get(TREASURE_HUNT_TABLE_ID)
    assert table is not None
    assert table.definition.rules_key == MatchRulesKey.TREASURE_HUNT.value
    assert table.phase is MatchPhase.LOBBY
    # Stay in Cove — table path has no arena transfer.
    assert a.player.room_id == COVE_INTERNAL
    assert b.player.room_id == COVE_INTERNAL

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
    assert StartTableGamePacket(game_name="TreasureHunt").encode() in a.outbound
    assert StartTableGamePacket(game_name="TreasureHunt").encode() in b.outbound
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
    # Compact Houdini-shaped gz: map size tokens + flat board CSV.
    assert any(
        f"%xt%gz%{COVE_INTERNAL}%{TREASURE_HUNT_MAP_SIZE}%{TREASURE_HUNT_MAP_SIZE}%" in p
        for p in a.outbound
    )

    # Near-end: known pot + one dig left for seat 0 → shared settle via ``z#zm``.
    match = table.active_match
    assert match is not None and match.state is not None
    match.state["turns_left"] = 1
    match.state["coins_found"] = 4
    match.state["gems_found"] = 0
    match.state["emerald_found"] = 0
    match.state["turn"] = 0
    match.state["_payload"] = match.rules.wire_state(match.state)
    expected_coins = 4  # shared pot 4 → score 40 → MatchSettler ÷10

    a.outbound.clear()
    b.outbound.clear()
    await router.dispatch(
        ConnectionPhase.WORLD,
        decode_packet("%xt%z%zm%-1%right%1%"),
        HandlerDeps().bind(a, engine),
        session=a,
    )
    expected_move = GameMovePacket(
        room_id=COVE_INTERNAL,
        seat_index=0,
        move=("rightbutton1_mc", "right", 1),
    ).encode()
    assert expected_move in a.outbound
    assert expected_move in b.outbound
    assert GameOverPacket(room_id=COVE_INTERNAL, coins=expected_coins).encode() in a.outbound
    assert GameOverPacket(room_id=COVE_INTERNAL, coins=expected_coins).encode() in b.outbound
    assert await engine.economy.balance(1) == expected_coins
    assert await engine.economy.balance(2) == expected_coins
    assert a.player.table_id is None
    assert b.player.table_id is None
    assert a.player.playing is False
    assert table.active_match is None
    assert table.occupied_count == 0
    assert a.player.room_id == COVE_INTERNAL


@pytest.mark.asyncio
async def test_treasure_hunt_mid_match_leave_forfeits() -> None:
    engine = WorldEngine(world_id="1", capacity=50)
    assert engine.tables is not None
    a = memory_session("a", _player(1))
    b = memory_session("b", _player(2))
    await engine.attach_session(a, a.player)  # type: ignore[arg-type]
    await engine.attach_session(b, b.player)  # type: ignore[arg-type]
    await engine.rooms.join(a, COVE_EXT_ID)
    await engine.rooms.join(b, COVE_EXT_ID)
    a.phase = ConnectionPhase.WORLD
    b.phase = ConnectionPhase.WORLD
    router = build_world_router()

    join_wire = f"%xt%a%jt%{COVE_INTERNAL}%{TREASURE_HUNT_TABLE_ID}%"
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

    table = engine.tables.get(TREASURE_HUNT_TABLE_ID)
    assert table is not None and table.active_match is not None
    # Pot-so-far: 3 coins → remaining player keeps 3 after ÷10 settle.
    table.active_match.state["coins_found"] = 3
    table.active_match.state["gems_found"] = 0
    table.active_match.state["emerald_found"] = 0

    a.outbound.clear()
    b.outbound.clear()
    await router.dispatch(
        ConnectionPhase.WORLD,
        decode_packet(f"%xt%a%lt%{COVE_INTERNAL}%"),
        HandlerDeps().bind(a, engine),
        session=a,
    )
    assert CloseTableGamePacket(nickname="p1").encode() in b.outbound
    assert GameOverPacket(room_id=COVE_INTERNAL, coins=0).encode() in a.outbound
    assert GameOverPacket(room_id=COVE_INTERNAL, coins=3).encode() in b.outbound
    assert a.player is not None and a.player.table_id is None
    assert b.player is not None and b.player.table_id is None
    assert table.active_match is None
    assert (
        UpdateTablePacket(
            room_id=COVE_INTERNAL,
            table_id=TREASURE_HUNT_TABLE_ID,
            player_count=0,
        ).encode()
        in b.outbound
    )


@pytest.mark.asyncio
async def test_treasure_hunt_single_jz_does_not_start_until_second() -> None:
    engine = WorldEngine(world_id="1", capacity=50)
    assert engine.tables is not None
    a = memory_session("a", _player(1))
    b = memory_session("b", _player(2))
    await engine.attach_session(a, a.player)  # type: ignore[arg-type]
    await engine.attach_session(b, b.player)  # type: ignore[arg-type]
    await engine.rooms.join(a, COVE_EXT_ID)
    await engine.rooms.join(b, COVE_EXT_ID)

    await engine.tables.join_table(a, TREASURE_HUNT_TABLE_ID)
    await engine.tables.join_table(b, TREASURE_HUNT_TABLE_ID)
    a.outbound.clear()
    result = await engine.tables.join_table_game(a)
    assert not isinstance(result, MatchError)
    assert result.started is False
    assert StartTableGamePacket(game_name="TreasureHunt").encode() not in a.outbound
    table = engine.tables.get(TREASURE_HUNT_TABLE_ID)
    assert table is not None
    assert table.active_match is None


@pytest.mark.asyncio
async def test_treasure_hunt_dig_broadcast_and_turn_switch() -> None:
    """Seat 0 digs ``right|0`` → multi-token ``zm``; turn becomes seat 1."""
    engine = WorldEngine(world_id="1", capacity=50)
    assert engine.tables is not None
    a = memory_session("a", _player(1))
    b = memory_session("b", _player(2))
    await engine.attach_session(a, a.player)  # type: ignore[arg-type]
    await engine.attach_session(b, b.player)  # type: ignore[arg-type]
    await engine.rooms.join(a, COVE_EXT_ID)
    await engine.rooms.join(b, COVE_EXT_ID)

    await engine.tables.join_table(a, TREASURE_HUNT_TABLE_ID)
    await engine.tables.join_table(b, TREASURE_HUNT_TABLE_ID)
    await engine.tables.join_table_game(a)
    await engine.tables.join_table_game(b)
    table = engine.tables.get(TREASURE_HUNT_TABLE_ID)
    assert table is not None and table.active_match is not None

    a.outbound.clear()
    b.outbound.clear()
    result = await engine.tables.apply_move(a, "right|0")
    assert not isinstance(result, MatchError)
    assert result.input.finished is False
    expected = GameMovePacket(
        room_id=COVE_INTERNAL,
        seat_index=0,
        move=("rightbutton0_mc", "right", 0),
    ).encode()
    assert expected in a.outbound
    assert expected in b.outbound
    assert table.active_match.state["turn"] == 1
    # Shared pot scores track winnings × multiplier even mid-match.
    assert result.input.scores[0] == result.input.scores[1]
    assert result.input.scores[0] % TREASURE_HUNT_SCORE_MULTIPLIER == 0
