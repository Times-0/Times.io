"""Thin Ice sibling module — room 909 rules engine via shared XT path.

Handler surface stays shared (`session.py` ``j#jg`` / ``z#zo`` / ``z#lz``).
Domain settle uses :class:`~timesio.domain.games.thin_ice.ThinIceRules`
(Timeline ÷10 + wiki maze scoring; Houdini-shaped stamp end-screen on ``zo``).
"""

from __future__ import annotations

from timesio.domain.games.thin_ice import (
    THIN_ICE,
    THIN_ICE_RULES,
    ThinIceRules,
)

__all__ = ["THIN_ICE", "THIN_ICE_RULES", "ThinIceRules"]
