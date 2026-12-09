"""Paint By Letters book 3 (room 919) — solo score stub.

Clean-room: Club Penguin Protocol wiki / CP games.jsonp room ids + MIT Houdini
``default_score_games`` (919 listed → score credited 1:1, not ``score // 10``).

Sibling of room 917 (``PAINT_BY_LETTERS``) and room 918 (``PAINT_BY_LETTERS_BOOK2``).
"""

from __future__ import annotations

from timesio.domain.game_session import MiniGameDefinition, ScoreCreditMode

PAINT_BY_LETTERS_BOOK3 = MiniGameDefinition(
    key="paint3",
    name="Paint By Letters Book 3",
    room_ext_id=919,
    score_mode=ScoreCreditMode.RAW_SCORE,
)

__all__ = ["PAINT_BY_LETTERS_BOOK3"]
