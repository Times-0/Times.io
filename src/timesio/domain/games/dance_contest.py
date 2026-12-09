"""Dance Contest (room 952) — solo score stub.

Clean-room: Club Penguin Protocol wiki / CP games.jsonp room ids + MIT Houdini
``default_score_games`` (952 listed → score credited 1:1, not ``score // 10``).
"""

from __future__ import annotations

from timesio.domain.game_session import MiniGameDefinition, ScoreCreditMode

DANCE_CONTEST = MiniGameDefinition(
    key="dance",
    name="Dance Contest",
    room_ext_id=952,
    score_mode=ScoreCreditMode.RAW_SCORE,
)

__all__ = ["DANCE_CONTEST"]
