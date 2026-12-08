"""Buddy-category (`b#`) package — list / find / request / accept / remove.

Holds shared category body types and re-exports the public surface.
Per-opcode handlers register from sibling modules.

Opcode discovery (clean-room; no GPL Timeline copy):
public Club Penguin Protocol wiki Standard Packets + MIT Houdini
``b#gb`` / ``b#bf`` / ``b#br`` / ``b#ba`` / ``b#rb``.
"""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field

from timesio.protocol.handlers.buddy.router import buddy_router


class BuddyFindBody(BaseModel):
    """``b#bf`` args: buddy penguin id to locate."""

    model_config = ConfigDict(frozen=True)

    buddy_id: int = Field(ge=1)


class BuddyRequestBody(BaseModel):
    """``b#br`` args: penguin id to request as buddy."""

    model_config = ConfigDict(frozen=True)

    buddy_id: int = Field(ge=1)


class BuddyAcceptBody(BaseModel):
    """``b#ba`` args: penguin id whose pending request to accept."""

    model_config = ConfigDict(frozen=True)

    buddy_id: int = Field(ge=1)


class BuddyRemoveBody(BaseModel):
    """``b#rb`` args: penguin id to remove from buddy list."""

    model_config = ConfigDict(frozen=True)

    buddy_id: int = Field(ge=1)


# Handlers import bodies from this package; load them after bodies are defined.
from timesio.protocol.handlers.buddy.accept import accept_buddy  # noqa: E402
from timesio.protocol.handlers.buddy.find import find_buddy  # noqa: E402
from timesio.protocol.handlers.buddy.list_buddies import get_buddies  # noqa: E402
from timesio.protocol.handlers.buddy.remove import remove_buddy  # noqa: E402
from timesio.protocol.handlers.buddy.request import request_buddy  # noqa: E402

__all__ = [
    "BuddyAcceptBody",
    "BuddyFindBody",
    "BuddyRemoveBody",
    "BuddyRequestBody",
    "accept_buddy",
    "buddy_router",
    "find_buddy",
    "get_buddies",
    "remove_buddy",
    "request_buddy",
]
