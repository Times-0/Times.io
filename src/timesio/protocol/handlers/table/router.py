"""Table-category (`a#`) packet router."""

from __future__ import annotations

from timesio.enums import ConnectionPhase, XtCategory
from timesio.protocol.router import PacketRouter

table_router = PacketRouter(
    prefix=XtCategory.TABLE,
    phases=(ConnectionPhase.WORLD,),
)

__all__ = ["table_router"]
