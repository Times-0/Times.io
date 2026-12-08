"""Ninja-category PacketRouter (`ni#`)."""

from __future__ import annotations

from timesio.enums import ConnectionPhase, XtCategory
from timesio.protocol.router import PacketRouter

ninja_router = PacketRouter(
    prefix=XtCategory.NINJA,
    phases=(ConnectionPhase.WORLD,),
)

__all__ = ["ninja_router"]
