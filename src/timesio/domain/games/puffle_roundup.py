"""Puffle Round-Up (room 902) — solo score stub.

Clean-room: Club Penguin Protocol wiki / CP games.jsonp room ids + MIT Houdini
``default_score_games`` (902 not listed → coins = ``score // 10``).
"""

from __future__ import annotations

from timesio.domain.game_session import MiniGameDefinition, ScoreCreditMode

PUFFLE_ROUNDUP = MiniGameDefinition(
    key="roundup",
    name="Puffle Round-Up",
    room_ext_id=902,
    score_mode=ScoreCreditMode.DIVIDE_BY_TEN,
)

__all__ = ["PUFFLE_ROUNDUP"]
