"""Aqua Grabber (room 916) — solo score stub.

Clean-room: Club Penguin Protocol wiki / CP games.jsonp room ids + MIT Houdini
``default_score_games`` (916 listed → score credited 1:1, not ``score // 10``).
"""

from __future__ import annotations

from timesio.domain.game_session import MiniGameDefinition, ScoreCreditMode

AQUA_GRABBER = MiniGameDefinition(
    key="aqua",
    name="Aqua Grabber",
    room_ext_id=916,
    score_mode=ScoreCreditMode.RAW_SCORE,
)

__all__ = ["AQUA_GRABBER"]
