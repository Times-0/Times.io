"""Waddle match-entry category PacketRouter (`w#`)."""

from __future__ import annotations

from timesio.enums import ConnectionPhase, XtCategory
from timesio.protocol.router import PacketRouter

waddle_game_router = PacketRouter(
    prefix=XtCategory.WADDLE_GAME,
    phases=(ConnectionPhase.WORLD,),
)

__all__ = ["waddle_game_router"]
