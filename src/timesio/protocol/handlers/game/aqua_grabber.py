"""Aqua Grabber sibling module — room 916 rules engine via shared XT path.

Handler surface stays shared (`session.py` ``j#jg`` / ``z#zo`` / ``z#lz``).
Domain settle uses :class:`~timesio.domain.games.aqua_grabber.AquaGrabberRules`
(Timeline ÷10 + wiki treasures/missions; Houdini-shaped stamp end-screen on ``zo``).
"""

from __future__ import annotations

from timesio.domain.games.aqua_grabber import (
    AQUA_GRABBER,
    AQUA_GRABBER_RULES,
    AquaGrabberRules,
)

__all__ = ["AQUA_GRABBER", "AQUA_GRABBER_RULES", "AquaGrabberRules"]
