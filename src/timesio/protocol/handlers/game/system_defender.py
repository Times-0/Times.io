"""System Defender arcade sibling — registers room 950 via ``GameSessionService``.

Handler surface is shared (`session.py`). Medal grants remain on
``f#epfgrantreward`` (EPF handlers); this module only mounts the arcade
enter/score/leave definition.
"""

from __future__ import annotations

from timesio.domain.games.system_defender import SYSTEM_DEFENDER_ARCADE

__all__ = ["SYSTEM_DEFENDER_ARCADE"]
