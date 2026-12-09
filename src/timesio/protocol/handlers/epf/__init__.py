"""EPF / PSA spy-phone + mission entry category.

Holds shared category body types and re-exports the public surface.
Per-opcode handlers register from sibling modules.

Opcode discovery (clean-room; no GPL Timeline copy):
public Club Penguin Protocol wiki Standard Packets + MIT Houdini
``f#epfga`` / ``epfsa`` / ``epfgr`` / ``epfgf`` / ``epfsf`` / ``epfai`` /
``epfgm`` / ``spy`` / ``epfgrantreward``; Spy Drills ``z#zr`` / ``z#zc``;
medal-stamp check ``z#epfsf``.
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


class GrantEpfRewardBody(BaseModel):
    """``f#epfgrantreward`` args: System Defender medal grant (capped in domain)."""

    model_config = ConfigDict(frozen=True)

    medals: int = Field(ge=0)


class CompleteSpyDrillBody(BaseModel):
    """``z#zc`` args: Spy Drills completion medals (capped in domain)."""

    model_config = ConfigDict(frozen=True)

    medals: int = Field(ge=0)


class CheckEpfMedalBody(BaseModel):
    """``z#epfsf`` args: stamp id to verify for medal awards."""

    model_config = ConfigDict(frozen=True)

    stamp_id: int = Field(ge=1)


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
from timesio.protocol.handlers.epf.grant_reward import grant_epf_reward  # noqa: E402
from timesio.protocol.handlers.epf.medal_check import check_epf_medal  # noqa: E402
from timesio.protocol.handlers.epf.messages import get_com_messages  # noqa: E402
from timesio.protocol.handlers.epf.points import get_agent_points  # noqa: E402
from timesio.protocol.handlers.epf.spy import open_spy_phone  # noqa: E402
from timesio.protocol.handlers.epf.spy_drills import (  # noqa: E402
    complete_spy_drill,
    get_spy_drills,
)

__all__ = [
    "AddEpfItemBody",
    "CheckEpfMedalBody",
    "CompleteSpyDrillBody",
    "GrantEpfRewardBody",
    "SetFieldOpStatusBody",
    "add_epf_item",
    "check_epf_medal",
    "complete_spy_drill",
    "epf_router",
    "get_agent_points",
    "get_agent_status",
    "get_com_messages",
    "get_field_op_status",
    "get_spy_drills",
    "grant_epf_reward",
    "open_spy_phone",
    "set_agent_status",
    "set_field_op_status",
]
