"""Smoothie Smash sibling module — registers room 959 via ``GameSessionService``.

Handler surface is shared (`session.py`); this module documents the
title and re-exports its definition for tests / mounts.
"""

from __future__ import annotations

from timesio.domain.games.smoothie_smash import SMOOTHIE_SMASH

__all__ = ["SMOOTHIE_SMASH"]
