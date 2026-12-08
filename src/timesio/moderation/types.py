"""Pydantic boundary types for chat moderation decisions."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field

from timesio.enums import ChatFilterDecision


class ChatModerationResult(BaseModel):
    """Decision returned by rules and/or the optional LLM port."""

    model_config = ConfigDict(frozen=True)

    decision: ChatFilterDecision = ChatFilterDecision.ALLOW
    score: float | None = Field(default=None, ge=0.0, le=100.0)
    reason: str | None = None
    source: str = "rules"

    @property
    def allowed(self) -> bool:
        return self.decision is ChatFilterDecision.ALLOW
