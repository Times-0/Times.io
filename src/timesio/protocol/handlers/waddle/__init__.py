"""Waddle-category handlers (`z#`) — join/leave/list + stub match moves.

Shared category types/helpers live here; per-opcode handlers stay in sibling modules.
Solo arcade ``z#zo`` / ``z#lz`` register from ``handlers.game.session`` when that
package is mounted (see ``handlers.__init__``). EPF Spy Drills ``z#zr`` / ``z#zc``
and medal-stamp ``z#epfsf`` register from ``handlers.epf`` sibling modules.
Card-Jitsu mat ``z#jmm`` / ``lmm`` / ``jsen`` / ``gwcj`` register from
``handlers.ninja`` sibling modules. Active-game ``z#jz`` (tables + Sled arena)
registers from ``table_game``.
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
from timesio.protocol.handlers.waddle.table_game import join_table_game

__all__ = [
    "GetWaddleBody",
    "JoinWaddleBody",
    "SendMoveBody",
    "get_game",
    "get_waddle",
    "join_table_game",
    "join_waddle",
    "leave_waddle",
    "send_move",
    "waddle_router",
]
