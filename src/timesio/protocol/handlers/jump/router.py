"""Jump-category PacketRouter (`q#`)."""

from __future__ import annotations

from timesio.enums import ConnectionPhase, XtCategory
from timesio.protocol.router import PacketRouter

jump_router = PacketRouter(
    prefix=XtCategory.JUMP,
    phases=(ConnectionPhase.WORLD,),
)

__all__ = ["jump_router"]
