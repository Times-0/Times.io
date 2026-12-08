"""Deterministic chat rules (run before optional LLM)."""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from timesio.enums import ChatFilterDecision
from timesio.moderation.types import ChatModerationResult


@dataclass(slots=True)
class RulesChatModerator:
    """Substring / pattern rules. Fail closed on rule hits (never reach LLM).

    ``blocked_terms`` is operator-configured (empty by default so the repo does not
    ship a hard-coded slur list). Length / empty checks always apply.
    """

    blocked_terms: frozenset[str] = field(default_factory=frozenset)
    max_length: int = 96
    _pattern: re.Pattern[str] | None = field(default=None, init=False, repr=False)

    def __post_init__(self) -> None:
        terms = sorted(t.lower() for t in self.blocked_terms if t)
        if not terms:
            self._pattern = None
            return
        escaped = [re.escape(term) for term in terms]
        self._pattern = re.compile(rf"(?:{'|'.join(escaped)})", re.IGNORECASE)

    def evaluate(self, text: str) -> ChatModerationResult:
        stripped = text.strip()
        if not stripped:
            return ChatModerationResult(
                decision=ChatFilterDecision.BLOCK,
                reason="empty",
                source="rules",
            )
        if len(stripped) > self.max_length:
            return ChatModerationResult(
                decision=ChatFilterDecision.BLOCK,
                reason="too_long",
                source="rules",
            )
        if self._pattern is not None and self._pattern.search(stripped) is not None:
            return ChatModerationResult(
                decision=ChatFilterDecision.BLOCK,
                reason="blocked_term",
                source="rules",
            )
        return ChatModerationResult(decision=ChatFilterDecision.ALLOW, source="rules")
