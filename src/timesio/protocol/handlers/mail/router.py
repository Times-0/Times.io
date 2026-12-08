"""Mail-category PacketRouter (`l#`)."""

from __future__ import annotations

from timesio.enums import ConnectionPhase, XtCategory
from timesio.protocol.router import PacketRouter

mail_router = PacketRouter(
    prefix=XtCategory.MAIL,
    phases=(ConnectionPhase.WORLD,),
)

__all__ = ["mail_router"]
