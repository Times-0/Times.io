"""Typed Redis / in-memory rate limiters (sliding window + token bucket).

Fail policy (infra errors — not algorithm denials)
-------------------------------------------------
* **fail-closed** (login + admin defaults): Redis/backend errors → **deny**.
  Prefer protection over availability for credential / staff surfaces.
* **fail-open** (chat default): Redis/backend errors → **allow**.
  Prefer chat availability; spam is softer than brute-force risk.

Algorithm denials (limit exceeded) always deny regardless of fail policy.
"""

from __future__ import annotations

import time
import uuid
from collections import defaultdict, deque
from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Protocol, runtime_checkable

from pydantic import BaseModel, ConfigDict, Field

from timesio.enums import (
    RateLimitAlgorithm,
    RateLimitFailPolicy,
    RateLimitSurface,
    RedisKeyPrefix,
)
from timesio.infra.redis import RedisPort

_PREFIX_BY_SURFACE: Mapping[RateLimitSurface, RedisKeyPrefix] = {
    RateLimitSurface.LOGIN: RedisKeyPrefix.LOGIN_RATE,
    RateLimitSurface.CHAT: RedisKeyPrefix.CHAT_RATE,
    RateLimitSurface.ADMIN: RedisKeyPrefix.ADMIN_RATE,
}


class RateLimitPolicy(BaseModel):
    """Pydantic boundary for one rate-limit surface."""

    model_config = ConfigDict(frozen=True)

    surface: RateLimitSurface
    algorithm: RateLimitAlgorithm = RateLimitAlgorithm.SLIDING_WINDOW
    limit: int = Field(default=5, ge=1)
    window_seconds: float = Field(default=60.0, gt=0)
    # Token-bucket capacity defaults to ``limit``; refill rate = limit / window.
    capacity: int | None = Field(default=None, ge=1)
    fail_policy: RateLimitFailPolicy = RateLimitFailPolicy.FAIL_CLOSED

    def redis_prefix(self) -> RedisKeyPrefix:
        return _PREFIX_BY_SURFACE[self.surface]

    def bucket_capacity(self) -> int:
        return self.capacity if self.capacity is not None else self.limit

    def refill_per_second(self) -> float:
        return float(self.limit) / self.window_seconds


@runtime_checkable
class RateLimiter(Protocol):
    """Allow / deny one subject key for a configured policy."""

    policy: RateLimitPolicy

    async def allow(self, subject: str) -> bool: ...


def redis_rate_key(policy: RateLimitPolicy, subject: str) -> str:
    """``rl:{surface}:{subject}`` — no bare prefix strings at call sites."""
    return f"{policy.redis_prefix().value}:{subject}"


@dataclass(slots=True)
class MemoryRateLimiter:
    """Process-local limiter for unit tests / single-process MVP."""

    policy: RateLimitPolicy
    _windows: dict[str, deque[float]] = field(default_factory=lambda: defaultdict(deque))
    _buckets: dict[str, tuple[float, float]] = field(default_factory=dict)
    # (tokens, updated_at monotonic)

    async def allow(self, subject: str) -> bool:
        if self.policy.algorithm is RateLimitAlgorithm.TOKEN_BUCKET:
            return self._allow_token_bucket(subject)
        return self._allow_sliding_window(subject)

    def _allow_sliding_window(self, subject: str) -> bool:
        now = time.monotonic()
        bucket = self._windows[subject]
        cutoff = now - self.policy.window_seconds
        while bucket and bucket[0] < cutoff:
            bucket.popleft()
        if len(bucket) >= self.policy.limit:
            return False
        bucket.append(now)
        return True

    def _allow_token_bucket(self, subject: str) -> bool:
        now = time.monotonic()
        capacity = float(self.policy.bucket_capacity())
        tokens, updated = self._buckets.get(subject, (capacity, now))
        tokens = min(capacity, tokens + (now - updated) * self.policy.refill_per_second())
        if tokens < 1.0:
            self._buckets[subject] = (tokens, now)
            return False
        self._buckets[subject] = (tokens - 1.0, now)
        return True


@dataclass(slots=True)
class RedisRateLimiter:
    """redis.asyncio-backed limiter over :class:`RedisPort`.

    Sliding window uses a ZSET of event timestamps; token bucket stores
    ``tokens`` / ``updated_at`` in a hash. Both set a TTL ≈ 2× window.
    """

    redis: RedisPort
    policy: RateLimitPolicy

    def key_for(self, subject: str) -> str:
        return redis_rate_key(self.policy, subject)

    async def allow(self, subject: str) -> bool:
        try:
            if self.policy.algorithm is RateLimitAlgorithm.TOKEN_BUCKET:
                return await self._allow_token_bucket(subject)
            return await self._allow_sliding_window(subject)
        except Exception:
            return self.policy.fail_policy is RateLimitFailPolicy.FAIL_OPEN

    async def _allow_sliding_window(self, subject: str) -> bool:
        key = self.key_for(subject)
        now = time.time()
        cutoff = now - self.policy.window_seconds
        await self.redis.zremrangebyscore(key, "-inf", cutoff)
        count = await self.redis.zcard(key)
        if count >= self.policy.limit:
            await self.redis.expire(key, self._ttl_seconds())
            return False
        member = f"{now:.6f}:{uuid.uuid4().hex}"
        await self.redis.zadd(key, {member: now})
        await self.redis.expire(key, self._ttl_seconds())
        return True

    async def _allow_token_bucket(self, subject: str) -> bool:
        key = self.key_for(subject)
        now = time.time()
        capacity = float(self.policy.bucket_capacity())
        raw = await self.redis.hgetall(key)
        if raw:
            tokens = float(raw.get(b"tokens", b"0").decode())
            updated = float(raw.get(b"updated_at", b"0").decode())
        else:
            tokens = capacity
            updated = now
        tokens = min(capacity, tokens + (now - updated) * self.policy.refill_per_second())
        if tokens < 1.0:
            await self.redis.hset(
                key,
                {"tokens": f"{tokens:.6f}", "updated_at": f"{now:.6f}"},
            )
            await self.redis.expire(key, self._ttl_seconds())
            return False
        tokens -= 1.0
        await self.redis.hset(
            key,
            {"tokens": f"{tokens:.6f}", "updated_at": f"{now:.6f}"},
        )
        await self.redis.expire(key, self._ttl_seconds())
        return True

    def _ttl_seconds(self) -> int:
        return max(1, int(self.policy.window_seconds * 2) + 1)


def default_login_policy(
    *,
    limit: int = 5,
    window_seconds: float = 60.0,
    algorithm: RateLimitAlgorithm = RateLimitAlgorithm.TOKEN_BUCKET,
    fail_policy: RateLimitFailPolicy = RateLimitFailPolicy.FAIL_CLOSED,
) -> RateLimitPolicy:
    """Login defaults: token bucket, fail-closed."""
    return RateLimitPolicy(
        surface=RateLimitSurface.LOGIN,
        algorithm=algorithm,
        limit=limit,
        window_seconds=window_seconds,
        fail_policy=fail_policy,
    )


def default_chat_policy(
    *,
    limit: int = 5,
    window_seconds: float = 3.0,
    algorithm: RateLimitAlgorithm = RateLimitAlgorithm.SLIDING_WINDOW,
    fail_policy: RateLimitFailPolicy = RateLimitFailPolicy.FAIL_OPEN,
) -> RateLimitPolicy:
    """Chat defaults: sliding window, fail-open."""
    return RateLimitPolicy(
        surface=RateLimitSurface.CHAT,
        algorithm=algorithm,
        limit=limit,
        window_seconds=window_seconds,
        fail_policy=fail_policy,
    )


def default_admin_policy(
    *,
    limit: int = 10,
    window_seconds: float = 60.0,
    algorithm: RateLimitAlgorithm = RateLimitAlgorithm.TOKEN_BUCKET,
    fail_policy: RateLimitFailPolicy = RateLimitFailPolicy.FAIL_CLOSED,
) -> RateLimitPolicy:
    """Admin HTTP defaults: token bucket, fail-closed."""
    return RateLimitPolicy(
        surface=RateLimitSurface.ADMIN,
        algorithm=algorithm,
        limit=limit,
        window_seconds=window_seconds,
        fail_policy=fail_policy,
    )


def build_rate_limiter(
    policy: RateLimitPolicy,
    *,
    redis: RedisPort | None = None,
) -> RateLimiter:
    """Redis when provided; otherwise in-memory (tests / local without broker)."""
    if redis is not None:
        return RedisRateLimiter(redis=redis, policy=policy)
    return MemoryRateLimiter(policy=policy)


__all__ = [
    "MemoryRateLimiter",
    "RateLimitPolicy",
    "RateLimiter",
    "RedisRateLimiter",
    "build_rate_limiter",
    "default_admin_policy",
    "default_chat_policy",
    "default_login_policy",
    "redis_rate_key",
]
