"""Table seat handlers (`a#jt` / `lt` / `gt`)."""

from __future__ import annotations

from timesio.domain.session import Session
from timesio.domain.world import WorldEngine
from timesio.enums import TableAction
from timesio.errors import MatchError
from timesio.protocol.codec import DecodedPacket
from timesio.protocol.handlers.table import JoinTableBody
from timesio.protocol.handlers.table.router import table_router


@table_router.on(TableAction.JOIN_TABLE)
async def join_table(
    body: JoinTableBody,
    packet: DecodedPacket,
    session: Session,
    engine: WorldEngine,
) -> None:
    """``a#jt`` — seat at a room game table."""
    del packet
    if engine.tables is None:
        return
    result = await engine.tables.join_table(session, body.table_id)
    if isinstance(result, MatchError) and result.wire is not None:
        await session.write(result.wire.as_packet())


@table_router.on(TableAction.LEAVE_TABLE)
async def leave_table(
    packet: DecodedPacket,
    session: Session,
    engine: WorldEngine,
) -> None:
    """``a#lt`` — leave the current table seat."""
    del packet
    if engine.tables is None:
        return
    result = await engine.tables.leave_table(session)
    if isinstance(result, MatchError) and result.wire is not None:
        await session.write(result.wire.as_packet())


@table_router.on(TableAction.GET_TABLES)
async def get_tables(
    packet: DecodedPacket,
    session: Session,
    engine: WorldEngine,
) -> None:
    """``a#gt`` — list table populations in the current room."""
    del packet
    if engine.tables is None:
        return
    result = await engine.tables.get_tables(session)
    if isinstance(result, MatchError) and result.wire is not None:
        await session.write(result.wire.as_packet())


__all__ = [
    "get_tables",
    "join_table",
    "leave_table",
]
