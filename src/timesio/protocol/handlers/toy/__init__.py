"""Toy-category (`t#`) package — open / close toy bag books.

Holds shared category body types and re-exports the public surface.
Per-opcode handlers register from sibling modules.

Opcode discovery (clean-room; no GPL Timeline copy):
public Club Penguin Protocol wiki Standard Packets + MIT Houdini
``t#at`` / ``t#rt`` (open / close player book).
"""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field

from timesio.protocol.handlers.toy.router import toy_router


class AddToyBody(BaseModel):
    """``t#at`` args: toy / redemption-book catalog id to open."""

    model_config = ConfigDict(frozen=True)

    toy_id: int = Field(ge=1)


# Handlers import bodies from this package; load them after bodies are defined.
from timesio.protocol.handlers.toy.close import remove_toy  # noqa: E402
from timesio.protocol.handlers.toy.open import add_toy  # noqa: E402

__all__ = [
    "AddToyBody",
    "add_toy",
    "remove_toy",
    "toy_router",
]
