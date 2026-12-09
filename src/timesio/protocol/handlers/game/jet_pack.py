"""Jet Pack Adventure sibling module — registers room 906 via ``GameSessionService``.

Handler surface is shared (`session.py`); this module documents the
title and re-exports its definition for tests / mounts.
"""

from __future__ import annotations

from timesio.domain.games.jet_pack import JET_PACK

__all__ = ["JET_PACK"]
