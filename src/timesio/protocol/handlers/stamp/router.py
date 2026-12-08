"""Stamp-category PacketRouter (`st#`)."""

from __future__ import annotations

from timesio.enums import ConnectionPhase, XtCategory
from timesio.protocol.router import PacketRouter

stamp_router = PacketRouter(
    prefix=XtCategory.STAMP,
    phases=(ConnectionPhase.WORLD,),
)

__all__ = ["stamp_router"]
