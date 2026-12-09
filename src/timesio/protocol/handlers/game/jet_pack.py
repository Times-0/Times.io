"""Jet Pack Adventure sibling module — room 906 rules engine via shared XT path.

Handler surface stays shared (`session.py` ``j#jg`` / ``z#zo`` / ``z#lz``).
Domain settle uses :class:`~timesio.domain.games.jet_pack.JetPackRules`
(Timeline ÷10 + wiki collectables/fuel; Houdini-shaped stamp end-screen on ``zo``).
"""

from __future__ import annotations

from timesio.domain.games.jet_pack import (
    JET_PACK,
    JET_PACK_RULES,
    JetPackRules,
)

__all__ = ["JET_PACK", "JET_PACK_RULES", "JetPackRules"]
