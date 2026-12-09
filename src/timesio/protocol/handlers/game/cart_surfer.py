"""Cart Surfer sibling module — registers room 905 via ``GameSessionService``.

Handler surface is shared (`session.py`); this module documents the
representative title and re-exports its definition for tests / mounts.
"""

from __future__ import annotations

from timesio.domain.games.cart_surfer import CART_SURFER

__all__ = ["CART_SURFER"]
