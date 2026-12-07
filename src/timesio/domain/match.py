"""Match / waddle engine stub — after world/room + chat."""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum


class MatchKind(StrEnum):
    WADDLE = "waddle"
    TABLE = "table"
    SOLO_SCORE = "solo_score"


@dataclass
class MatchService:
    """Placeholder shared match lifecycle; stub MatchRules later."""

    enabled: bool = False

    async def join_lobby(self, match_id: str, penguin_id: int) -> None:
        raise NotImplementedError("match/waddle deferred until after chat")
