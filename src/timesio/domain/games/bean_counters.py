"""Bean Counters (room 901) — solo score stub.

Clean-room: Club Penguin Protocol wiki / CP games.jsonp room ids + MIT Houdini
``default_score_games`` (901 not listed → coins = ``score // 10``).
"""

from __future__ import annotations

from timesio.domain.game_session import MiniGameDefinition, ScoreCreditMode

BEAN_COUNTERS = MiniGameDefinition(
    key="beans",
    name="Bean Counters",
    room_ext_id=901,
    score_mode=ScoreCreditMode.DIVIDE_BY_TEN,
)

__all__ = ["BEAN_COUNTERS"]
