"""DJ3K (room 926) — solo score stub.

Clean-room: Club Penguin Protocol wiki / CP games.jsonp room ids + MIT Houdini
``default_score_games`` (926 not listed → coins = ``score // 10``).
"""

from __future__ import annotations

from timesio.domain.game_session import MiniGameDefinition, ScoreCreditMode

DJ3K = MiniGameDefinition(
    key="dj3k",
    name="DJ3K",
    room_ext_id=926,
    score_mode=ScoreCreditMode.DIVIDE_BY_TEN,
)

__all__ = ["DJ3K"]
