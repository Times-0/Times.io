"""Jet Pack Adventure (room 906) — solo score stub.

Clean-room: Club Penguin Protocol wiki / CP games.jsonp room ids + MIT Houdini
``default_score_games`` (906 listed → score credited 1:1, not ``score // 10``).
"""

from __future__ import annotations

from timesio.domain.game_session import MiniGameDefinition, ScoreCreditMode

JET_PACK = MiniGameDefinition(
    key="jetpack",
    name="Jet Pack Adventure",
    room_ext_id=906,
    score_mode=ScoreCreditMode.RAW_SCORE,
)

__all__ = ["JET_PACK"]
