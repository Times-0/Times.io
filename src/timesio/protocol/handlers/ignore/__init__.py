"""Ignore-category (`n#`) package — list / add / remove block list.

Holds shared category body types and re-exports the public surface.
Per-opcode handlers register from sibling modules.

Opcode discovery (clean-room; no GPL Timeline copy):
public Club Penguin Protocol wiki Standard Packets + MIT Houdini
``n#gn`` / ``n#an`` / ``n#rn``.
"""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field

from timesio.protocol.handlers.ignore.router import ignore_router


class AddIgnoreBody(BaseModel):
    """``n#an`` args: penguin id to ignore."""

    model_config = ConfigDict(frozen=True)

    ignored_id: int = Field(ge=1)


class RemoveIgnoreBody(BaseModel):
    """``n#rn`` args: penguin id to un-ignore."""

    model_config = ConfigDict(frozen=True)

    ignored_id: int = Field(ge=1)


# Handlers import bodies from this package; load them after bodies are defined.
from timesio.protocol.handlers.ignore.add import add_ignore  # noqa: E402
from timesio.protocol.handlers.ignore.list_ignore import get_ignore_list  # noqa: E402
from timesio.protocol.handlers.ignore.remove import remove_ignore  # noqa: E402

__all__ = [
    "AddIgnoreBody",
    "RemoveIgnoreBody",
    "add_ignore",
    "get_ignore_list",
    "ignore_router",
    "remove_ignore",
]
