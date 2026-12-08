"""Rules + LLM moderation port (timeout fail-open)."""

from __future__ import annotations

import asyncio
from dataclasses import dataclass

import httpx
import pytest

from timesio.enums import ChatFilterDecision, ModerationTimeoutPolicy
from timesio.infra.redis import FakeRedis
from timesio.moderation import (
    ChatModerationResult,
    ChatModerationService,
    HttpxLlmModerator,
    MemoryChatRateLimiter,
    NullLlmModerator,
    RedisChatRateLimiter,
    RulesChatModerator,
    decision_from_score,
)


def test_decision_from_score_thresholds() -> None:
    assert decision_from_score(0) is ChatFilterDecision.ALLOW
    assert decision_from_score(60) is ChatFilterDecision.ALLOW
    assert decision_from_score(60.1) is ChatFilterDecision.MUTE
    assert decision_from_score(80.1) is ChatFilterDecision.KICK
    assert decision_from_score(90.1) is ChatFilterDecision.BAN


def test_rules_block_empty_long_and_terms() -> None:
    rules = RulesChatModerator(blocked_terms=frozenset({"badword"}), max_length=8)
    assert rules.evaluate("   ").decision is ChatFilterDecision.BLOCK
    assert rules.evaluate("toolonggg").decision is ChatFilterDecision.BLOCK
    assert rules.evaluate("say badword here").decision is ChatFilterDecision.BLOCK
    assert rules.evaluate("hello").decision is ChatFilterDecision.ALLOW


@dataclass(slots=True)
class _CountingLlm:
    calls: int = 0

    async def score(self, text: str) -> ChatModerationResult:
        del text
        self.calls += 1
        return ChatModerationResult(decision=ChatFilterDecision.ALLOW, source="llm")


@dataclass(slots=True)
class _SlowLlm:
    async def score(self, text: str) -> ChatModerationResult:
        del text
        await asyncio.sleep(1.0)
        return ChatModerationResult(decision=ChatFilterDecision.ALLOW, source="llm")


@dataclass(slots=True)
class _BrokenLlm:
    async def score(self, text: str) -> ChatModerationResult:
        del text
        raise RuntimeError("boom")


@pytest.mark.asyncio
async def test_moderation_rules_short_circuit_skips_llm() -> None:
    llm = _CountingLlm()
    service = ChatModerationService(
        rules=RulesChatModerator(blocked_terms=frozenset({"nope"})),
        llm=llm,
    )
    result = await service.moderate("nope")
    assert result.decision is ChatFilterDecision.BLOCK
    assert result.source == "rules"
    assert llm.calls == 0


@pytest.mark.asyncio
async def test_llm_timeout_fail_open_and_fail_closed() -> None:
    open_svc = ChatModerationService(
        llm=_SlowLlm(),
        timeout_seconds=0.01,
        timeout_policy=ModerationTimeoutPolicy.FAIL_OPEN,
    )
    open_result = await open_svc.moderate("hello")
    assert open_result.decision is ChatFilterDecision.ALLOW
    assert open_result.reason == "llm_timeout"

    closed_svc = ChatModerationService(
        llm=_SlowLlm(),
        timeout_seconds=0.01,
        timeout_policy=ModerationTimeoutPolicy.FAIL_CLOSED,
    )
    closed_result = await closed_svc.moderate("hello")
    assert closed_result.decision is ChatFilterDecision.BLOCK
    assert closed_result.reason == "llm_timeout"


@pytest.mark.asyncio
async def test_llm_error_fail_open() -> None:
    service = ChatModerationService(
        llm=_BrokenLlm(),
        timeout_policy=ModerationTimeoutPolicy.FAIL_OPEN,
    )
    result = await service.moderate("hello")
    assert result.decision is ChatFilterDecision.ALLOW
    assert result.reason == "llm_error"


@pytest.mark.asyncio
async def test_null_llm_allows() -> None:
    result = await NullLlmModerator().score("hi")
    assert result.allowed


@pytest.mark.asyncio
async def test_httpx_llm_moderator_parses_score() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        assert str(request.url) == "https://mod.example/score"
        return httpx.Response(200, json={"score": 85.0, "label": "toxic"})

    transport = httpx.MockTransport(handler)
    async with httpx.AsyncClient(transport=transport) as client:
        llm = HttpxLlmModerator(
            url="https://mod.example/score",
            client=client,
            timeout_seconds=1.0,
        )
        result = await llm.score("bad")
    assert result.decision is ChatFilterDecision.KICK
    assert result.score == 85.0
    assert result.reason == "toxic"


@pytest.mark.asyncio
async def test_memory_and_redis_rate_limiters() -> None:
    memory = MemoryChatRateLimiter(max_messages=2, window_seconds=60.0)
    assert await memory.allow(1) is True
    assert await memory.allow(1) is True
    assert await memory.allow(1) is False

    redis = FakeRedis()
    redis_rl = RedisChatRateLimiter(redis=redis, max_messages=2, window_seconds=60)
    assert await redis_rl.allow(9) is True
    assert await redis_rl.allow(9) is True
    assert await redis_rl.allow(9) is False
