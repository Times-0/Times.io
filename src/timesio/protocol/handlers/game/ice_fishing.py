"""Ice Fishing sibling module — registers room 904 via ``GameSessionService``.

Handler surface is shared (`session.py`); this module documents the
representative title and re-exports its definition for tests / mounts.
"""

from __future__ import annotations

from timesio.domain.games.ice_fishing import ICE_FISHING

__all__ = ["ICE_FISHING"]
