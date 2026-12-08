"""Ignore-category PacketRouter (`n#`)."""

from __future__ import annotations

from timesio.enums import ConnectionPhase, XtCategory
from timesio.protocol.router import PacketRouter

ignore_router = PacketRouter(
    prefix=XtCategory.IGNORE,
    phases=(ConnectionPhase.WORLD,),
)

__all__ = ["ignore_router"]
