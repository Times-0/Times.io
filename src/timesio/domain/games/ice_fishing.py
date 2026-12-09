"""Ice Fishing (room 904) — representative solo score stub.

Clean-room: Club Penguin Protocol wiki game rooms + MIT Houdini
``default_score_games`` (score credited 1:1, not ``score // 10``).
"""

from __future__ import annotations

from timesio.domain.game_session import MiniGameDefinition, ScoreCreditMode

ICE_FISHING = MiniGameDefinition(
    key="fish",
    name="Ice Fishing",
    room_ext_id=904,
    score_mode=ScoreCreditMode.RAW_SCORE,
)

__all__ = ["ICE_FISHING"]
