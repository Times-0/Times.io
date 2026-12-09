"""Cart Surfer sibling module — room 905 rules engine via shared XT path.

Handler surface stays shared (`session.py` ``j#jg`` / ``z#zo`` / ``z#lz``).
Domain settle uses :class:`~timesio.domain.games.cart_surfer.CartSurferRules`
(Timeline ÷10 + wiki tricks; Houdini-shaped stamp end-screen on ``zo``).
"""

from __future__ import annotations

from timesio.domain.games.cart_surfer import (
    CART_SURFER,
    CART_SURFER_RULES,
    CartSurferRules,
)

__all__ = ["CART_SURFER", "CART_SURFER_RULES", "CartSurferRules"]
