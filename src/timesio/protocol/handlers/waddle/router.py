"""Waddle-category (`z#`) packet router."""

from __future__ import annotations

from timesio.enums import ConnectionPhase, XtCategory
from timesio.protocol.router import PacketRouter

waddle_router = PacketRouter(
    prefix=XtCategory.WADDLE,
    phases=(ConnectionPhase.WORLD,),
)

__all__ = ["waddle_router"]
