"""Paint By Letters book 2 (room 918) — solo score stub.

Clean-room: Club Penguin Protocol wiki / CP games.jsonp room ids + MIT Houdini
``default_score_games`` (918 listed → score credited 1:1, not ``score // 10``).

Sibling of room 917 (``PAINT_BY_LETTERS``) and room 919 (``PAINT_BY_LETTERS_BOOK3``).
"""

from __future__ import annotations

from timesio.domain.game_session import MiniGameDefinition, ScoreCreditMode

PAINT_BY_LETTERS_BOOK2 = MiniGameDefinition(
    key="paint2",
    name="Paint By Letters Book 2",
    room_ext_id=918,
    score_mode=ScoreCreditMode.RAW_SCORE,
)

__all__ = ["PAINT_BY_LETTERS_BOOK2"]
