"""Waddle-category handlers (`z#`) — join/leave/list + stub match moves.

Shared category types/helpers live here; per-opcode handlers stay in sibling modules.
Solo arcade ``z#zo`` / ``z#lz`` register from ``handlers.game.session`` when that
package is mounted (see ``handlers.__init__``). EPF Spy Drills ``z#zr`` / ``z#zc``
and medal-stamp ``z#epfsf`` register from ``handlers.epf`` sibling modules.
Card-Jitsu mat ``z#jmm`` / ``lmm`` / ``jsen`` / ``gwcj`` register from
``handlers.ninja`` sibling modules.
"""

from __future__ import annotations

from timesio.protocol.handlers.waddle.lobby import (
    GetWaddleBody,
    JoinWaddleBody,
    get_waddle,
    join_waddle,
    leave_waddle,
)
from timesio.protocol.handlers.waddle.match import SendMoveBody, get_game, send_move
from timesio.protocol.handlers.waddle.router import waddle_router

__all__ = [
    "GetWaddleBody",
    "JoinWaddleBody",
    "SendMoveBody",
    "get_game",
    "get_waddle",
    "join_waddle",
    "leave_waddle",
    "send_move",
    "waddle_router",
]
