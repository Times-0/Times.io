"""Igloo / furniture-category PacketRouter (`g#`)."""

from __future__ import annotations

from timesio.enums import ConnectionPhase, XtCategory
from timesio.protocol.router import PacketRouter

igloo_router = PacketRouter(
    prefix=XtCategory.IGLOO,
    phases=(ConnectionPhase.WORLD,),
)

__all__ = ["igloo_router"]
