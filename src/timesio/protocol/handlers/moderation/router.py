"""Moderation-tool (`o#`) packet router."""

from __future__ import annotations

from timesio.enums import ConnectionPhase, XtCategory
from timesio.protocol.router import PacketRouter

moderation_router = PacketRouter(
    prefix=XtCategory.MODERATION,
    phases=(ConnectionPhase.WORLD,),
)

__all__ = ["moderation_router"]
