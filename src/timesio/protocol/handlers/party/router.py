"""Party-category (`party#`) packet router."""

from __future__ import annotations

from timesio.enums import ConnectionPhase, XtCategory
from timesio.protocol.router import PacketRouter

party_router = PacketRouter(
    prefix=XtCategory.PARTY,
    phases=(ConnectionPhase.WORLD,),
)

__all__ = ["party_router"]
