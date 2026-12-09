"""Paint By Letters (room 917 / book1) — solo score stub.

Clean-room: Club Penguin Protocol wiki / CP games.jsonp room ids + MIT Houdini
``default_score_games`` (917 listed → score credited 1:1, not ``score // 10``).

Sibling book rooms: ``PAINT_BY_LETTERS_BOOK2`` (918), ``PAINT_BY_LETTERS_BOOK3`` (919).
"""

from __future__ import annotations

from timesio.domain.game_session import MiniGameDefinition, ScoreCreditMode

PAINT_BY_LETTERS = MiniGameDefinition(
    key="paint",
    name="Paint By Letters",
    room_ext_id=917,
    score_mode=ScoreCreditMode.RAW_SCORE,
)

__all__ = ["PAINT_BY_LETTERS"]
