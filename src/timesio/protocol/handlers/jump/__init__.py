"""Jump-category (`q#`) package — server-jump Redis confirm mint.

Holds shared category body types and re-exports the public surface.
Per-opcode handlers register from sibling modules.

Opcode discovery (clean-room; no GPL Timeline copy):
Club Penguin Protocol / private-server behavior inventory for ``q#sj``
(server-jump confirm + room ``sjf`` notify). Confirm tokens reuse the same
Redis ``conf:{penguinId}`` helpers as login → ``j#js``. Distinct from
``u#sj`` joke broadcast.
"""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict

from timesio.protocol.handlers.jump.router import jump_router


class ServerJumpBody(BaseModel):
    """``q#sj`` args: optional mode token (``jumpline`` for JumpLine clients)."""

    model_config = ConfigDict(frozen=True)

    mode: str = ""


# Handlers import bodies from this package; load them after bodies are defined.
from timesio.protocol.handlers.jump.server_jump import server_jump  # noqa: E402

__all__ = [
    "ServerJumpBody",
    "jump_router",
    "server_jump",
]
