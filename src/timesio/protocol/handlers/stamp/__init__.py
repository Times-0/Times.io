"""Stamp-category (`st#`) package — list / earn / recent / cover.

Holds shared category body types and re-exports the public surface.
Per-opcode handlers register from sibling modules.

Opcode discovery (clean-room; no GPL Timeline copy):
public Club Penguin Protocol wiki Standard Packets + MIT Houdini
``st#gps`` / ``st#sse`` / ``st#gmres`` / ``st#gsbcd`` / ``st#ssbcd``
(outbound earn notify ``aabs``). Wiki typo ``gbscd`` → wire ``gsbcd``.
"""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field

from timesio.protocol.handlers.stamp.router import stamp_router


class GetPlayerStampsBody(BaseModel):
    """``st#gps`` args: penguin id whose stamp book to load."""

    model_config = ConfigDict(frozen=True)

    penguin_id: int = Field(ge=1)


class EarnStampBody(BaseModel):
    """``st#sse`` args: stamp catalog id to award."""

    model_config = ConfigDict(frozen=True)

    stamp_id: int = Field(ge=1)


class GetStampBookCoverBody(BaseModel):
    """``st#gsbcd`` args: penguin id whose stamp-book cover to load."""

    model_config = ConfigDict(frozen=True)

    penguin_id: int = Field(ge=1)


# Handlers import bodies from this package; load them after bodies are defined.
from timesio.protocol.handlers.stamp.earn import send_stamp_earned  # noqa: E402
from timesio.protocol.handlers.stamp.get_cover import (  # noqa: E402
    get_stamp_book_cover,
)
from timesio.protocol.handlers.stamp.list_stamps import get_player_stamps  # noqa: E402
from timesio.protocol.handlers.stamp.recent import (  # noqa: E402
    get_recently_earned_stamps,
)
from timesio.protocol.handlers.stamp.set_cover import (  # noqa: E402
    set_stamp_book_cover,
)

__all__ = [
    "EarnStampBody",
    "GetPlayerStampsBody",
    "GetStampBookCoverBody",
    "get_player_stamps",
    "get_recently_earned_stamps",
    "get_stamp_book_cover",
    "send_stamp_earned",
    "set_stamp_book_cover",
    "stamp_router",
]
