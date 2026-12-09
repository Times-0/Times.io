"""Hydro-Hopper sibling module — room 903 rules engine via shared XT path.

Handler surface stays shared (`session.py` ``j#jg`` / ``z#zo`` / ``z#lz``).
Domain settle uses :class:`~timesio.domain.games.hydro_hopper.HydroHopperRules`
(wiki scoring + Houdini-shaped stamp end-screen on ``zo``).
"""

from __future__ import annotations

from timesio.domain.games.hydro_hopper import (
    HYDRO_HOPPER,
    HYDRO_HOPPER_RULES,
    HydroHopperRules,
)

__all__ = ["HYDRO_HOPPER", "HYDRO_HOPPER_RULES", "HydroHopperRules"]
