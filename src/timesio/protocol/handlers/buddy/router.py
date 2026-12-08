"""Buddy-category PacketRouter (`b#`)."""

from __future__ import annotations

from timesio.enums import ConnectionPhase, XtCategory
from timesio.protocol.router import PacketRouter

buddy_router = PacketRouter(
    prefix=XtCategory.BUDDY,
    phases=(ConnectionPhase.WORLD,),
)

__all__ = ["buddy_router"]
