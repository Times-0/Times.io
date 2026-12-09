"""Paint By Letters book 2 sibling — registers room 918 via ``GameSessionService``.

Handler surface is shared (`session.py`); this module documents the
title and re-exports its definition for tests / mounts.
"""

from __future__ import annotations

from timesio.domain.games.paint_by_letters_book2 import PAINT_BY_LETTERS_BOOK2

__all__ = ["PAINT_BY_LETTERS_BOOK2"]
