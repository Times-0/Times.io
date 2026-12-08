"""Message-category (`m#`) packet router."""

from __future__ import annotations

from timesio.enums import ConnectionPhase, XtCategory
from timesio.protocol.router import PacketRouter

message_router = PacketRouter(
    prefix=XtCategory.MESSAGE,
    phases=(ConnectionPhase.WORLD,),
)

__all__ = ["message_router"]
