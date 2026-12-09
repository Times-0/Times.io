"""Catchin' Waves sibling module — room 912 rules engine via shared XT path.

Handler surface stays shared (`session.py` ``j#jg`` / ``z#zo`` / ``z#lz``).
Domain settle uses :class:`~timesio.domain.games.catchin_waves.CatchinWavesRules`
(Timeline ÷10 + wiki tricks/modes; Houdini-shaped stamp end-screen on ``zo``).
"""

from __future__ import annotations

from timesio.domain.games.catchin_waves import (
    CATCHIN_WAVES,
    CATCHIN_WAVES_RULES,
    CatchinWavesRules,
)

__all__ = ["CATCHIN_WAVES", "CATCHIN_WAVES_RULES", "CatchinWavesRules"]
