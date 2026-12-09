"""Catchin' Waves sibling module — registers room 912 via ``GameSessionService``.

Handler surface is shared (`session.py`); this module documents the
title and re-exports its definition for tests / mounts.
"""

from __future__ import annotations

from timesio.domain.games.catchin_waves import CATCHIN_WAVES

__all__ = ["CATCHIN_WAVES"]
