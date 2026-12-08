"""Setting / outfit-category PacketRouter (`s#`)."""

from __future__ import annotations

from timesio.enums import ConnectionPhase, XtCategory
from timesio.protocol.router import PacketRouter

setting_router = PacketRouter(
    prefix=XtCategory.SETTING,
    phases=(ConnectionPhase.WORLD,),
)

__all__ = ["setting_router"]
