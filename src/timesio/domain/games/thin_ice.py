"""Thin Ice (room 909) — solo score stub.

Clean-room: Club Penguin Protocol wiki / CP games.jsonp room ids + MIT Houdini
``default_score_games`` (909 not listed → coins = ``score // 10``).
"""

from __future__ import annotations

from timesio.domain.game_session import MiniGameDefinition, ScoreCreditMode

THIN_ICE = MiniGameDefinition(
    key="thinice",
    name="Thin Ice",
    room_ext_id=909,
    score_mode=ScoreCreditMode.DIVIDE_BY_TEN,
)

__all__ = ["THIN_ICE"]
