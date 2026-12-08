"""EPF / PSA spy-phone category (`f#`) — agent, field ops, medals, COM.

Holds shared category body types and re-exports the public surface.
Per-opcode handlers register from sibling modules.

Opcode discovery (clean-room; no GPL Timeline copy):
public Club Penguin Protocol wiki Standard Packets + MIT Houdini
``f#epfga`` / ``epfsa`` / ``epfgr`` / ``epfgf`` / ``epfsf`` / ``epfai`` /
``epfgm`` / ``spy``.
"""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field

from timesio.protocol.handlers.epf.router import epf_router


class SetFieldOpStatusBody(BaseModel):
    """``f#epfsf`` args: next field-op status (must be current + 1)."""

    model_config = ConfigDict(frozen=True)

    status: int = Field(ge=0, le=2)


class AddEpfItemBody(BaseModel):
    """``f#epfai`` args: EPF catalog item id to buy with medals."""

    model_config = ConfigDict(frozen=True)

    item_id: int = Field(ge=1)


# Handlers import bodies from this package; load them after bodies are defined.
from timesio.protocol.handlers.epf.agent import (  # noqa: E402
    get_agent_status,
    set_agent_status,
)
from timesio.protocol.handlers.epf.buy import add_epf_item  # noqa: E402
from timesio.protocol.handlers.epf.field_ops import (  # noqa: E402
    get_field_op_status,
    set_field_op_status,
)
from timesio.protocol.handlers.epf.messages import get_com_messages  # noqa: E402
from timesio.protocol.handlers.epf.points import get_agent_points  # noqa: E402
from timesio.protocol.handlers.epf.spy import open_spy_phone  # noqa: E402

__all__ = [
    "AddEpfItemBody",
    "SetFieldOpStatusBody",
    "add_epf_item",
    "epf_router",
    "get_agent_points",
    "get_agent_status",
    "get_com_messages",
    "get_field_op_status",
    "open_spy_phone",
    "set_agent_status",
    "set_field_op_status",
]
