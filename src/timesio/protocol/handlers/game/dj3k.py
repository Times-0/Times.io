"""DJ3K sibling module — registers room 926 via ``GameSessionService``.

Handler surface is shared (`session.py`); this module documents the
title and re-exports its definition for tests / mounts.
"""

from __future__ import annotations

from timesio.domain.games.dj3k import DJ3K

__all__ = ["DJ3K"]
