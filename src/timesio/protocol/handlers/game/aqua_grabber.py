"""Aqua Grabber sibling module — registers room 916 via ``GameSessionService``.

Handler surface is shared (`session.py`); this module documents the
title and re-exports its definition for tests / mounts.
"""

from __future__ import annotations

from timesio.domain.games.aqua_grabber import AQUA_GRABBER

__all__ = ["AQUA_GRABBER"]
