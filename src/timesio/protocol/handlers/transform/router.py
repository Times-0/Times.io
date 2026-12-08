"""Player-transform category (`pt#`) packet router."""

from __future__ import annotations

from timesio.enums import ConnectionPhase, XtCategory
from timesio.protocol.router import PacketRouter

transform_router = PacketRouter(
    prefix=XtCategory.TRANSFORM,
    phases=(ConnectionPhase.WORLD,),
)

__all__ = ["transform_router"]
