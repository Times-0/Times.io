"""System Defender (room 950) — solo arcade enter/score/leave stub.

Clean-room: Club Penguin Protocol wiki / CP games.jsonp room ids + MIT Houdini
``default_score_games`` (950 listed → score credited 1:1, not ``score // 10``).

Opcode split (intentional):
- Shared arcade surface here: ``j#jg`` / ``z#zo`` / ``z#lz`` for room 950.
- Medal grants stay on EPF ``f#epfgrantreward`` (``domain/epf_missions.py`` /
  ``handlers/epf/grant_reward.py``) — not folded into ``z#zo``. Full tower
  engine remains deferred (pipeline #5 / #6b).
"""

from __future__ import annotations

from timesio.domain.game_session import MiniGameDefinition, ScoreCreditMode

SYSTEM_DEFENDER_ARCADE = MiniGameDefinition(
    key="defender",
    name="System Defender",
    room_ext_id=950,
    score_mode=ScoreCreditMode.RAW_SCORE,
)

__all__ = ["SYSTEM_DEFENDER_ARCADE"]
