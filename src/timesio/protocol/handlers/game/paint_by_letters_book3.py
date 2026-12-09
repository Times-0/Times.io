"""Paint By Letters book 3 sibling — registers room 919 via ``GameSessionService``.

Handler surface is shared (`session.py`); this module documents the
title and re-exports its definition for tests / mounts.
"""

from __future__ import annotations

from timesio.domain.games.paint_by_letters_book3 import PAINT_BY_LETTERS_BOOK3

__all__ = ["PAINT_BY_LETTERS_BOOK3"]
