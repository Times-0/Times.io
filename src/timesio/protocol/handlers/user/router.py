"""User-category PacketRouter (`u#`)."""

from __future__ import annotations

from timesio.enums import ConnectionPhase, XtCategory
from timesio.protocol.router import PacketRouter

user_router = PacketRouter(
    prefix=XtCategory.USER,
    phases=(ConnectionPhase.WORLD_PRE_JS, ConnectionPhase.WORLD),
)

__all__ = ["user_router"]
