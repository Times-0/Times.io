"""Cart Surfer (room 905) — representative solo score stub.

Clean-room: Club Penguin Protocol wiki game rooms + MIT Houdini
``default_score_games`` (score credited 1:1, not ``score // 10``).
"""

from __future__ import annotations

from timesio.domain.game_session import MiniGameDefinition, ScoreCreditMode

CART_SURFER = MiniGameDefinition(
    key="cart",
    name="Cart Surfer",
    room_ext_id=905,
    score_mode=ScoreCreditMode.RAW_SCORE,
)

__all__ = ["CART_SURFER"]
