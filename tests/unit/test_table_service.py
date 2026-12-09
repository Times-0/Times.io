"""In-memory ``TableService`` seat lifecycle."""

from __future__ import annotations

import pytest

from timesio.domain.match_rules.find_four import FindFourMatchRules
from timesio.domain.match_rules.mancala import MancalaMatchRules
from timesio.domain.match_rules.treasure_hunt import (
    COVE_EXT_ID,
    TREASURE_HUNT_TABLE_IDS,
    TreasureHuntMatchRules,
)
from timesio.domain.player import PlayerRuntime
from timesio.domain.session import memory_session
from timesio.domain.table import TableDefinition, TableService
from timesio.domain.world import WorldEngine
from timesio.enums import MatchFailureKind, MatchKind, MatchRulesKey
from timesio.errors import MatchError
from timesio.protocol.packets import GetTablesPacket, JoinTablePacket, UpdateTablePacket


def _player(pid: int, nickname: str | None = None) -> PlayerRuntime:
    return PlayerRuntime(penguin_id=pid, nickname=nickname or f"p{pid}")


@pytest.mark.asyncio
async def test_seed_default_tables_in_coffee_shop() -> None:
    engine = WorldEngine(world_id="1", capacity=20)
    assert engine.tables is not None
    assert engine.tables.get(1) is not None
    assert engine.tables.get(2) is not None
    assert engine.tables.get(1).definition.room_ext_id == 110
    assert engine.tables.get(1).definition.kind is MatchKind.TABLE
    assert engine.tables.get(1).definition.rules_key == MatchRulesKey.FIND_FOUR.value
    from timesio.domain.extensions import unwrap_match_rules

    assert isinstance(unwrap_match_rules(engine.tables.get(1).rules), FindFourMatchRules)


@pytest.mark.asyncio
async def test_seed_default_tables_in_book_room_mancala() -> None:
    engine = WorldEngine(world_id="1", capacity=20)
    assert engine.tables is not None
    for table_id in range(100, 105):
        table = engine.tables.get(table_id)
        assert table is not None
        assert table.definition.room_ext_id == 111
        assert table.definition.kind is MatchKind.TABLE
        assert table.definition.rules_key == MatchRulesKey.MANCALA.value
        from timesio.domain.extensions import unwrap_match_rules

        assert isinstance(unwrap_match_rules(table.rules), MancalaMatchRules)


@pytest.mark.asyncio
async def test_seed_default_tables_in_cove_treasure_hunt() -> None:
    engine = WorldEngine(world_id="1", capacity=20)
    assert engine.tables is not None
    for table_id in TREASURE_HUNT_TABLE_IDS:
        table = engine.tables.get(table_id)
        assert table is not None
        assert table.definition.room_ext_id == COVE_EXT_ID
        assert table.definition.kind is MatchKind.TABLE
        assert table.definition.rules_key == MatchRulesKey.TREASURE_HUNT.value
        from timesio.domain.extensions import unwrap_match_rules

        assert isinstance(unwrap_match_rules(table.rules), TreasureHuntMatchRules)


@pytest.mark.asyncio
async def test_join_get_leave_round_trip() -> None:
    engine = WorldEngine(world_id="1", capacity=20)
    assert engine.tables is not None
    a = memory_session("a", _player(1, "alice"))
    b = memory_session("b", _player(2, "bob"))
    await engine.attach_session(a, a.player)  # type: ignore[arg-type]
    await engine.attach_session(b, b.player)  # type: ignore[arg-type]
    await engine.rooms.join(a, 110)
    await engine.rooms.join(b, 110)
    a.outbound.clear()
    b.outbound.clear()

    joined = await engine.tables.join_table(a, 1)
    assert not isinstance(joined, MatchError)
    assert joined.seat_index == 0
    assert JoinTablePacket(room_id=2, table_id=1, seat=1).encode() in a.outbound
    assert UpdateTablePacket(room_id=2, table_id=1, player_count=1).encode() in b.outbound

    a.outbound.clear()
    gt = await engine.tables.get_tables(a)
    assert isinstance(gt, GetTablesPacket)
    assert gt.entries == ("1|alice", "2|")

    left = await engine.tables.leave_table(a)
    assert not isinstance(left, MatchError)
    assert left.seat_index == 0
    assert a.player is not None and a.player.table_id is None


@pytest.mark.asyncio
async def test_register_custom_table() -> None:
    engine = WorldEngine(world_id="1", capacity=20, seed_builtin_tables=False)
    assert engine.tables is not None
    engine.tables.register(
        TableDefinition(table_id=9, room_ext_id=100, seat_count=3, rules_key="findfour")
    )
    session = memory_session("s", _player(5))
    await engine.attach_session(session, session.player)  # type: ignore[arg-type]
    await engine.rooms.join(session, 100)
    result = await engine.tables.join_table(session, 9)
    assert not isinstance(result, MatchError)
    assert result.seat_index == 0


@pytest.mark.asyncio
async def test_busy_when_already_waddling() -> None:
    engine = WorldEngine(world_id="1", capacity=20)
    assert engine.tables is not None
    session = memory_session("s", _player(1))
    await engine.attach_session(session, session.player)  # type: ignore[arg-type]
    await engine.rooms.join(session, 110)
    assert session.player is not None
    session.player.waddling = True

    err = await engine.tables.join_table(session, 1)
    assert isinstance(err, MatchError)
    assert err.kind is MatchFailureKind.BUSY


@pytest.mark.asyncio
async def test_table_service_bind_rooms() -> None:
    engine = WorldEngine(world_id="1", capacity=10, seed_builtin_tables=False)
    assert engine.tables is not None
    tables = TableService(rooms=engine.rooms)
    tables.bind_rooms(engine.rooms)
    tables.register(TableDefinition(table_id=3, room_ext_id=110, seat_count=2))
    assert tables.get(3) is not None
