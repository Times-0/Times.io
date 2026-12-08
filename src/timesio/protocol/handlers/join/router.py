"""Join-category (`j#`) packet router."""

from __future__ import annotations

from timesio.enums import ConnectionPhase, XtCategory
from timesio.protocol.router import PacketRouter

join_router = PacketRouter(
    prefix=XtCategory.JOIN,
    phases=(ConnectionPhase.WORLD_PRE_JS, ConnectionPhase.WORLD),
)

__all__ = ["join_router"]
