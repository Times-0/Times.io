"""Hydro-Hopper sibling module — registers room 903 via ``GameSessionService``.

Handler surface is shared (`session.py`); this module documents the
title and re-exports its definition for tests / mounts.
"""

from __future__ import annotations

from timesio.domain.games.hydro_hopper import HYDRO_HOPPER

__all__ = ["HYDRO_HOPPER"]
