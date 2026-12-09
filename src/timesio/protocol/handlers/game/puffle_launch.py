"""Puffle Launch sibling module — registers room 955 via ``GameSessionService``.

Handler surface is shared (`session.py`); this module documents the
title and re-exports its definition for tests / mounts.
"""

from __future__ import annotations

from timesio.domain.games.puffle_launch import PUFFLE_LAUNCH

__all__ = ["PUFFLE_LAUNCH"]
