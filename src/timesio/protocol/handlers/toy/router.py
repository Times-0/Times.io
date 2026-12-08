"""Toy-category PacketRouter (`t#`)."""

from __future__ import annotations

from timesio.enums import ConnectionPhase, XtCategory
from timesio.protocol.router import PacketRouter

toy_router = PacketRouter(
    prefix=XtCategory.TOY,
    phases=(ConnectionPhase.WORLD,),
)

__all__ = ["toy_router"]
