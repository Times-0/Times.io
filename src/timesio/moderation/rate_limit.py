"""Chat rate-limit adapters over the shared infra :class:`RateLimiter`."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Protocol, runtime_checkable

from timesio.enums import RateLimitAlgorithm, RateLimitFailPolicy, RateLimitSurface
from timesio.infra.rate_limit import (
    MemoryRateLimiter,
    RateLimiter,
    RateLimitPolicy,
    RedisRateLimiter,
    default_chat_policy,
)
from timesio.infra.redis import RedisPort


@runtime_checkable
class ChatRateLimiter(Protocol):
    async def allow(self, penguin_id: int) -> bool: ...


@dataclass(slots=True)
class MemoryChatRateLimiter:
    """In-process chat sliding window — default for unit tests."""

    max_messages: int = 5
    window_seconds: float = 3.0
    fail_policy: RateLimitFailPolicy = RateLimitFailPolicy.FAIL_OPEN
    _inner: MemoryRateLimiter = field(init=False, repr=False)

    def __post_init__(self) -> None:
        self._inner = MemoryRateLimiter(
            policy=RateLimitPolicy(
                surface=RateLimitSurface.CHAT,
                algorithm=RateLimitAlgorithm.SLIDING_WINDOW,
                limit=self.max_messages,
                window_seconds=self.window_seconds,
                fail_policy=self.fail_policy,
            )
        )

    async def allow(self, penguin_id: int) -> bool:
        return await self._inner.allow(str(penguin_id))


@dataclass(slots=True)
class RedisChatRateLimiter:
    """Redis chat limiter under ``rl:chat:{penguin_id}`` (sliding window)."""

    redis: RedisPort
    max_messages: int = 5
    window_seconds: int | float = 3
    fail_policy: RateLimitFailPolicy = RateLimitFailPolicy.FAIL_OPEN
    algorithm: RateLimitAlgorithm = RateLimitAlgorithm.SLIDING_WINDOW
    _inner: RedisRateLimiter = field(init=False, repr=False)

    def __post_init__(self) -> None:
        policy = default_chat_policy(
            limit=self.max_messages,
            window_seconds=float(self.window_seconds),
            algorithm=self.algorithm,
            fail_policy=self.fail_policy,
        )
        self._inner = RedisRateLimiter(redis=self.redis, policy=policy)

    async def allow(self, penguin_id: int) -> bool:
        return await self._inner.allow(str(penguin_id))


@dataclass(slots=True)
class InfraChatRateLimiter:
    """Thin adapter: shared :class:`RateLimiter` → :class:`ChatRateLimiter`."""

    limiter: RateLimiter

    async def allow(self, penguin_id: int) -> bool:
        return await self.limiter.allow(str(penguin_id))
