"""Compose rules + optional LLM with a configurable timeout policy (default fail-open)."""

from __future__ import annotations

import asyncio
from dataclasses import dataclass, field

from timesio.enums import ChatFilterDecision, ModerationTimeoutPolicy
from timesio.moderation.llm import LlmChatModeratorPort, NullLlmModerator
from timesio.moderation.rules import RulesChatModerator
from timesio.moderation.types import ChatModerationResult


@dataclass(slots=True)
class ChatModerationService:
    """Rules first; LLM second. LLM timeout uses ``timeout_policy`` (locked fail-open)."""

    rules: RulesChatModerator = field(default_factory=RulesChatModerator)
    llm: LlmChatModeratorPort = field(default_factory=NullLlmModerator)
    timeout_seconds: float = 0.35
    timeout_policy: ModerationTimeoutPolicy = ModerationTimeoutPolicy.FAIL_OPEN

    async def moderate(self, text: str) -> ChatModerationResult:
        rules_result = self.rules.evaluate(text)
        if not rules_result.allowed:
            return rules_result

        try:
            return await asyncio.wait_for(
                self.llm.score(text),
                timeout=self.timeout_seconds,
            )
        except TimeoutError:
            return self._on_llm_failure(reason="llm_timeout")
        except Exception:  # noqa: BLE001 — LLM outages must not wedge chat
            return self._on_llm_failure(reason="llm_error")

    def _on_llm_failure(self, *, reason: str) -> ChatModerationResult:
        if self.timeout_policy is ModerationTimeoutPolicy.FAIL_CLOSED:
            return ChatModerationResult(
                decision=ChatFilterDecision.BLOCK,
                reason=reason,
                source="llm_timeout_policy",
            )
        return ChatModerationResult(
            decision=ChatFilterDecision.ALLOW,
            reason=reason,
            source="llm_timeout_policy",
        )
