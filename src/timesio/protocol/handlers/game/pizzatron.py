"""Pizzatron 3000 sibling module — room 910 rules engine via shared XT path.

Handler surface stays shared (`session.py` ``j#jg`` / ``z#zo`` / ``z#lz``).
Domain settle uses :class:`~timesio.domain.games.pizzatron.PizzatronRules`
(Timeline ÷10 + wiki tips/Candytron; Houdini-shaped stamp end-screen on ``zo``).
"""

from __future__ import annotations

from timesio.domain.games.pizzatron import (
    PIZZATRON,
    PIZZATRON_RULES,
    PizzatronRules,
)

__all__ = ["PIZZATRON", "PIZZATRON_RULES", "PizzatronRules"]
