"""Thin Ice sibling module — registers room 909 via ``GameSessionService``.

Handler surface is shared (`session.py`); this module documents the
title and re-exports its definition for tests / mounts.
"""

from __future__ import annotations

from timesio.domain.games.thin_ice import THIN_ICE

__all__ = ["THIN_ICE"]
