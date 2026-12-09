"""Hydro-Hopper (room 903) — solo score stub.

Clean-room: Club Penguin Protocol wiki / CP games.jsonp room ids + MIT Houdini
``default_score_games`` (903 not listed → coins = ``score // 10``).
"""

from __future__ import annotations

from timesio.domain.game_session import MiniGameDefinition, ScoreCreditMode

HYDRO_HOPPER = MiniGameDefinition(
    key="hydro",
    name="Hydro-Hopper",
    room_ext_id=903,
    score_mode=ScoreCreditMode.DIVIDE_BY_TEN,
)

__all__ = ["HYDRO_HOPPER"]
