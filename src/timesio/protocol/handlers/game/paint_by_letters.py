"""Paint By Letters sibling module — registers room 917 via ``GameSessionService``.

Handler surface is shared (`session.py`); this module documents the
title and re-exports its definition for tests / mounts.
"""

from __future__ import annotations

from timesio.domain.games.paint_by_letters import PAINT_BY_LETTERS

__all__ = ["PAINT_BY_LETTERS"]
