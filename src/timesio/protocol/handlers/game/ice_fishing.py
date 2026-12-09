"""Ice Fishing sibling module — room 904 rules engine via shared XT path.

Handler surface stays shared (`session.py` ``j#jg`` / ``z#zo`` / ``z#lz``).
Domain settle uses :class:`~timesio.domain.games.ice_fishing.IceFishingRules`
(wiki scoring + Houdini-shaped stamp end-screen on ``zo``).
"""

from __future__ import annotations

from timesio.domain.games.ice_fishing import (
    ICE_FISHING,
    ICE_FISHING_RULES,
    IceFishingRules,
)

__all__ = ["ICE_FISHING", "ICE_FISHING_RULES", "IceFishingRules"]
