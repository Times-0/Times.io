"""Dance Contest sibling module — registers room 952 via ``GameSessionService``.

Handler surface is shared (`session.py`); this module documents the
title and re-exports its definition for tests / mounts.
"""

from __future__ import annotations

from timesio.domain.games.dance_contest import DANCE_CONTEST

__all__ = ["DANCE_CONTEST"]
