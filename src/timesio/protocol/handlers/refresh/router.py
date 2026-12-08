"""Refresh-category (`r#`) packet router."""

from __future__ import annotations

from timesio.enums import ConnectionPhase, XtCategory
from timesio.protocol.router import PacketRouter

refresh_router = PacketRouter(
    prefix=XtCategory.REFRESH,
    phases=(ConnectionPhase.WORLD,),
)

__all__ = ["refresh_router"]
