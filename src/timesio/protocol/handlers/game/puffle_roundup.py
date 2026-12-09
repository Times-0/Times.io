"""Puffle Round-Up sibling module — room 902 rules engine via shared XT path.

Handler surface stays shared (`session.py` ``j#jg`` / ``z#zo`` / ``z#lz``).
Domain settle uses :class:`~timesio.domain.games.puffle_roundup.PuffleRoundUpRules`
(wiki scoring + Houdini-shaped stamp end-screen on ``zo``).
"""

from __future__ import annotations

from timesio.domain.games.puffle_roundup import (
    PUFFLE_ROUNDUP,
    PUFFLE_ROUNDUP_RULES,
    PuffleRoundUpRules,
)

__all__ = ["PUFFLE_ROUNDUP", "PUFFLE_ROUNDUP_RULES", "PuffleRoundUpRules"]
