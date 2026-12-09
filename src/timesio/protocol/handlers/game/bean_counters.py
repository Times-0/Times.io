"""Bean Counters sibling module — registers room 901 via ``GameSessionService``.

Handler surface is shared (`session.py`); this module documents the
title and re-exports its definition for tests / mounts.
"""

from __future__ import annotations

from timesio.domain.games.bean_counters import BEAN_COUNTERS

__all__ = ["BEAN_COUNTERS"]
