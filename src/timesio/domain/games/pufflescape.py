"""Pufflescape (room 957) — solo score stub.

Clean-room: Club Penguin Protocol wiki / CP games.jsonp room ids + MIT Houdini
``default_score_games`` (957 not listed → coins = ``score // 10``).
"""

from __future__ import annotations

from timesio.domain.game_session import MiniGameDefinition, ScoreCreditMode

PUFFLESCAPE = MiniGameDefinition(
    key="pufflescape",
    name="Pufflescape",
    room_ext_id=957,
    score_mode=ScoreCreditMode.DIVIDE_BY_TEN,
)

__all__ = ["PUFFLESCAPE"]
