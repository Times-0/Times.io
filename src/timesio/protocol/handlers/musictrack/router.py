"""Music-track category PacketRouter (`musictrack#`)."""

from __future__ import annotations

from timesio.enums import ConnectionPhase, XtCategory
from timesio.protocol.router import PacketRouter

musictrack_router = PacketRouter(
    prefix=XtCategory.MUSIC_TRACK,
    phases=(ConnectionPhase.WORLD,),
)

__all__ = ["musictrack_router"]
