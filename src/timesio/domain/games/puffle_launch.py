"""Puffle Launch (room 955) — solo score stub.

Clean-room: Club Penguin Protocol wiki / CP games.jsonp room ids + MIT Houdini
``default_score_games`` (955 not listed → coins = ``score // 10``).
"""

from __future__ import annotations

from timesio.domain.game_session import MiniGameDefinition, ScoreCreditMode

PUFFLE_LAUNCH = MiniGameDefinition(
    key="launch",
    name="Puffle Launch",
    room_ext_id=955,
    score_mode=ScoreCreditMode.DIVIDE_BY_TEN,
)

__all__ = ["PUFFLE_LAUNCH"]
