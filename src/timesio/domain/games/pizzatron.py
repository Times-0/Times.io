"""Pizzatron 3000 (room 910) — solo score stub.

Clean-room: Club Penguin Protocol wiki / CP games.jsonp room ids + MIT Houdini
``default_score_games`` (910 not listed → coins = ``score // 10``).
"""

from __future__ import annotations

from timesio.domain.game_session import MiniGameDefinition, ScoreCreditMode

PIZZATRON = MiniGameDefinition(
    key="pizzatron",
    name="Pizzatron 3000",
    room_ext_id=910,
    score_mode=ScoreCreditMode.DIVIDE_BY_TEN,
)

__all__ = ["PIZZATRON"]
