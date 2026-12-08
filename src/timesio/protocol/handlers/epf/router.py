"""EPF / spy-phone category PacketRouter (`f#`)."""

from __future__ import annotations

from timesio.enums import ConnectionPhase, XtCategory
from timesio.protocol.router import PacketRouter

epf_router = PacketRouter(
    prefix=XtCategory.EPF,
    phases=(ConnectionPhase.WORLD,),
)

__all__ = ["epf_router"]
