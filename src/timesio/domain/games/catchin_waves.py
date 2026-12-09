"""Catchin' Waves (room 912) — solo score stub.

Clean-room: Club Penguin Protocol wiki / CP games.jsonp room ids + MIT Houdini
``default_score_games`` (912 listed → score credited 1:1, not ``score // 10``).
"""

from __future__ import annotations

from timesio.domain.game_session import MiniGameDefinition, ScoreCreditMode

CATCHIN_WAVES = MiniGameDefinition(
    key="waves",
    name="Catchin' Waves",
    room_ext_id=912,
    score_mode=ScoreCreditMode.RAW_SCORE,
)

__all__ = ["CATCHIN_WAVES"]
