"""Optional LLM chat-moderation port (httpx) — product LLM features stay deferred."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol, runtime_checkable

import httpx
from pydantic import BaseModel, ConfigDict, Field

from timesio.enums import ChatFilterDecision
from timesio.moderation.types import ChatModerationResult

# Timeline-compatible toxicity thresholds (score 0–100).
_SCORE_BAN = 90.0
_SCORE_KICK = 80.0
_SCORE_MUTE = 60.0


class LlmScoreResponse(BaseModel):
    """Expected JSON body from the moderation HTTP API."""

    model_config = ConfigDict(extra="ignore")

    score: float = Field(ge=0.0, le=100.0)
    label: str | None = None


def decision_from_score(score: float) -> ChatFilterDecision:
    """Map a 0–100 toxicity score to an enforcement decision."""
    if score > _SCORE_BAN:
        return ChatFilterDecision.BAN
    if score > _SCORE_KICK:
        return ChatFilterDecision.KICK
    if score > _SCORE_MUTE:
        return ChatFilterDecision.MUTE
    return ChatFilterDecision.ALLOW


@runtime_checkable
class LlmChatModeratorPort(Protocol):
    """Async LLM scorer. Implementations must not block the event loop."""

    async def score(self, text: str) -> ChatModerationResult: ...


@dataclass(slots=True)
class NullLlmModerator:
    """No-op LLM — always allow (rules already ran)."""

    async def score(self, text: str) -> ChatModerationResult:
        del text
        return ChatModerationResult(
            decision=ChatFilterDecision.ALLOW,
            score=0.0,
            source="llm_null",
        )


@dataclass(slots=True)
class HttpxLlmModerator:
    """POST ``{"text": ...}`` to an HTTP moderation API; parse score JSON."""

    url: str
    timeout_seconds: float = 0.35
    client: httpx.AsyncClient | None = None

    async def score(self, text: str) -> ChatModerationResult:
        payload = {"text": text}
        if self.client is not None:
            response = await self.client.post(self.url, json=payload)
        else:
            async with httpx.AsyncClient(timeout=self.timeout_seconds) as client:
                response = await client.post(self.url, json=payload)
        response.raise_for_status()
        parsed = LlmScoreResponse.model_validate(response.json())
        decision = decision_from_score(parsed.score)
        return ChatModerationResult(
            decision=decision,
            score=parsed.score,
            reason=parsed.label,
            source="llm",
        )
