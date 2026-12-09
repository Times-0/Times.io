"""Pizzatron 3000 sibling module — registers room 910 via ``GameSessionService``.

Handler surface is shared (`session.py`); this module documents the
title and re-exports its definition for tests / mounts.
"""

from __future__ import annotations

from timesio.domain.games.pizzatron import PIZZATRON

__all__ = ["PIZZATRON"]
