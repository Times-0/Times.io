"""Puffle Round-Up sibling module — registers room 902 via ``GameSessionService``.

Handler surface is shared (`session.py`); this module documents the
title and re-exports its definition for tests / mounts.
"""

from __future__ import annotations

from timesio.domain.games.puffle_roundup import PUFFLE_ROUNDUP

__all__ = ["PUFFLE_ROUNDUP"]
