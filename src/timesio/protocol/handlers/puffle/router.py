"""Puffle-category PacketRouter (`p#`)."""

from __future__ import annotations

from timesio.enums import ConnectionPhase, XtCategory
from timesio.protocol.router import PacketRouter

puffle_router = PacketRouter(
    prefix=XtCategory.PUFFLE,
    phases=(ConnectionPhase.WORLD,),
)

__all__ = ["puffle_router"]
