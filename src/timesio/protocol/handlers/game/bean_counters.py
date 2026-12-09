"""Bean Counters sibling module — room 901 rules engine via shared XT path.

Handler surface stays shared (`session.py` ``j#jg`` / ``z#zo`` / ``z#lz``).
Domain settle uses :class:`~timesio.domain.games.bean_counters.BeanCountersRules`
(wiki scoring + Houdini-shaped stamp end-screen on ``zo``).
"""

from __future__ import annotations

from timesio.domain.games.bean_counters import (
    BEAN_COUNTERS,
    BEAN_COUNTERS_RULES,
    BeanCountersRules,
)

__all__ = ["BEAN_COUNTERS", "BEAN_COUNTERS_RULES", "BeanCountersRules"]
