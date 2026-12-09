"""Bits & Bolts (room 956) — solo score stub.

Clean-room: Club Penguin Protocol wiki / CP games.jsonp room ids + MIT Houdini
``default_score_games`` (956 not listed → coins = ``score // 10``).
"""

from __future__ import annotations

from timesio.domain.game_session import MiniGameDefinition, ScoreCreditMode

BITS_AND_BOLTS = MiniGameDefinition(
    key="bits",
    name="Bits & Bolts",
    room_ext_id=956,
    score_mode=ScoreCreditMode.DIVIDE_BY_TEN,
)

__all__ = ["BITS_AND_BOLTS"]
