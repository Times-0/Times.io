"""Bits & Bolts sibling module — registers room 956 via ``GameSessionService``.

Handler surface is shared (`session.py`); this module documents the
title and re-exports its definition for tests / mounts.
"""

from __future__ import annotations

from timesio.domain.games.bits_and_bolts import BITS_AND_BOLTS

__all__ = ["BITS_AND_BOLTS"]
