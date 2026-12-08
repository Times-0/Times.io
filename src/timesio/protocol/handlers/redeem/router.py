"""Redemption-code category PacketRouter (`red#`)."""

from __future__ import annotations

from timesio.enums import ConnectionPhase, XtCategory
from timesio.protocol.router import PacketRouter

redeem_router = PacketRouter(
    prefix=XtCategory.REDEEM,
    phases=(ConnectionPhase.WORLD,),
)

__all__ = ["redeem_router"]
