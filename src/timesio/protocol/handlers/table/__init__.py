"""Table-category handlers (`a#`) — join / leave / get seats.

Shared category body types live here; per-opcode handlers stay in sibling modules.

Opcode discovery (clean-room; no GPL Timeline copy):
MIT Houdini ``XTPacket('a', 'jt'|'lt'|'gt')`` — AS2 and AS3 share the opcodes.
Active Find Four play uses ``z#jz`` / ``zm`` / ``gz`` (waddle category).
"""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field

from timesio.protocol.handlers.table.router import table_router


class JoinTableBody(BaseModel):
    """``a#jt`` args: table id."""

    model_config = ConfigDict(frozen=True)

    table_id: int = Field(ge=1)


# Handlers import bodies from this package; load them after bodies are defined.
from timesio.protocol.handlers.table.seats import (  # noqa: E402
    get_tables,
    join_table,
    leave_table,
)

__all__ = [
    "JoinTableBody",
    "get_tables",
    "join_table",
    "leave_table",
    "table_router",
]
