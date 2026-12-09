"""Smoothie Smash (room 959) — solo score stub.

Clean-room: Club Penguin Protocol wiki / CP games.jsonp (``smoothie`` room 959)
+ MIT Houdini ``default_score_games`` (959 not listed → coins = ``score // 10``).
"""

from __future__ import annotations

from timesio.domain.game_session import MiniGameDefinition, ScoreCreditMode

SMOOTHIE_SMASH = MiniGameDefinition(
    key="smoothie",
    name="Smoothie Smash",
    room_ext_id=959,
    score_mode=ScoreCreditMode.DIVIDE_BY_TEN,
)

__all__ = ["SMOOTHIE_SMASH"]
