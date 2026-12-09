"""Pufflescape sibling module — registers room 957 via ``GameSessionService``.

Handler surface is shared (`session.py`); this module documents the
title and re-exports its definition for tests / mounts.
"""

from __future__ import annotations

from timesio.domain.games.pufflescape import PUFFLESCAPE

__all__ = ["PUFFLESCAPE"]
