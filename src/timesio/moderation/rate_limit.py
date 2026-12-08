"""Chat rate limiters (memory for tests; Redis sliding window for production)."""

from __future__ import annotations

import time
from collections import defaultdict, deque
from dataclasses import dataclass, field
from typing import Protocol, runtime_checkable

from timesio.enums import RedisKeyPrefix
from timesio.infra.redis import RedisPort


@runtime_checkable
class ChatRateLimiter(Protocol):
    async def allow(self, penguin_id: int) -> bool: ...


@dataclass(slots=True)
class MemoryChatRateLimiter:
    """In-process sliding window — default for unit tests and single-process MVP."""

    max_messages: int = 5
    window_seconds: float = 3.0
    _hits: dict[int, deque[float]] = field(default_factory=lambda: defaultdict(deque))

    async def allow(self, penguin_id: int) -> bool:
        now = time.monotonic()
        bucket = self._hits[penguin_id]
        cutoff = now - self.window_seconds
        while bucket and bucket[0] < cutoff:
            bucket.popleft()
        if len(bucket) >= self.max_messages:
            return False
        bucket.append(now)
        return True


@dataclass(slots=True)
class RedisChatRateLimiter:
    """Redis fixed-window counter under ``rl:chat:{penguin_id}``."""

    redis: RedisPort
    max_messages: int = 5
    window_seconds: int = 3

    def _key(self, penguin_id: int) -> str:
        return f"{RedisKeyPrefix.CHAT_RATE.value}:{penguin_id}"

    async def allow(self, penguin_id: int) -> bool:
        key = self._key(penguin_id)
        count = await self.redis.incr(key)
        if count == 1:
            await self.redis.expire(key, self.window_seconds)
        return int(count) <= self.max_messages
