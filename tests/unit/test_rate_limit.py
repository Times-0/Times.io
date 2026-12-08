"""Typed Redis / memory rate limiters (sliding window + token bucket)."""

from __future__ import annotations

import pytest

from timesio.auth.passwords import PasswordHasher
from timesio.auth.repository import MemoryAuthRepository
from timesio.auth.service import AuthService
from timesio.auth.worlds import WorldDirectory
from timesio.domain.presence import PresenceService
from timesio.enums import (
    AuthFailureKind,
    RateLimitAlgorithm,
    RateLimitFailPolicy,
    RateLimitSurface,
    RedisKeyPrefix,
)
from timesio.errors import AuthError
from timesio.infra.config import Settings
from timesio.infra.rate_limit import (
    MemoryRateLimiter,
    RateLimitPolicy,
    RedisRateLimiter,
    build_rate_limiter,
    default_admin_policy,
    default_chat_policy,
    default_login_policy,
    redis_rate_key,
)
from timesio.infra.redis import FakeRedis
from timesio.moderation import InfraChatRateLimiter, MemoryChatRateLimiter, RedisChatRateLimiter


def test_policy_defaults_and_keys() -> None:
    login = default_login_policy()
    assert login.surface is RateLimitSurface.LOGIN
    assert login.algorithm is RateLimitAlgorithm.TOKEN_BUCKET
    assert login.fail_policy is RateLimitFailPolicy.FAIL_CLOSED
    assert login.redis_prefix() is RedisKeyPrefix.LOGIN_RATE
    assert redis_rate_key(login, "dot") == "rl:login:dot"

    chat = default_chat_policy()
    assert chat.algorithm is RateLimitAlgorithm.SLIDING_WINDOW
    assert chat.fail_policy is RateLimitFailPolicy.FAIL_OPEN
    assert redis_rate_key(chat, "9") == "rl:chat:9"

    admin = default_admin_policy()
    assert admin.surface is RateLimitSurface.ADMIN
    assert admin.fail_policy is RateLimitFailPolicy.FAIL_CLOSED
    assert redis_rate_key(admin, "admin") == "rl:admin:admin"


def test_settings_rate_limit_defaults() -> None:
    settings = Settings()
    assert settings.login_rate_limit_fail_policy is RateLimitFailPolicy.FAIL_CLOSED
    assert settings.chat_rate_limit_fail_policy is RateLimitFailPolicy.FAIL_OPEN
    assert settings.admin_rate_limit_fail_policy is RateLimitFailPolicy.FAIL_CLOSED
    assert settings.login_rate_limit_algorithm is RateLimitAlgorithm.TOKEN_BUCKET
    assert settings.chat_rate_limit_algorithm is RateLimitAlgorithm.SLIDING_WINDOW


@pytest.mark.asyncio
async def test_memory_sliding_window() -> None:
    limiter = MemoryRateLimiter(
        policy=RateLimitPolicy(
            surface=RateLimitSurface.CHAT,
            algorithm=RateLimitAlgorithm.SLIDING_WINDOW,
            limit=2,
            window_seconds=60.0,
            fail_policy=RateLimitFailPolicy.FAIL_OPEN,
        )
    )
    assert await limiter.allow("a") is True
    assert await limiter.allow("a") is True
    assert await limiter.allow("a") is False
    assert await limiter.allow("b") is True


@pytest.mark.asyncio
async def test_memory_token_bucket() -> None:
    limiter = MemoryRateLimiter(
        policy=RateLimitPolicy(
            surface=RateLimitSurface.LOGIN,
            algorithm=RateLimitAlgorithm.TOKEN_BUCKET,
            limit=2,
            window_seconds=60.0,
            capacity=2,
            fail_policy=RateLimitFailPolicy.FAIL_CLOSED,
        )
    )
    assert await limiter.allow("u") is True
    assert await limiter.allow("u") is True
    assert await limiter.allow("u") is False


@pytest.mark.asyncio
async def test_redis_sliding_window() -> None:
    redis = FakeRedis()
    limiter = RedisRateLimiter(
        redis=redis,
        policy=default_chat_policy(limit=2, window_seconds=60.0),
    )
    assert await limiter.allow("7") is True
    assert await limiter.allow("7") is True
    assert await limiter.allow("7") is False
    assert await redis.zcard("rl:chat:7") == 2


@pytest.mark.asyncio
async def test_redis_token_bucket() -> None:
    redis = FakeRedis()
    limiter = RedisRateLimiter(
        redis=redis,
        policy=default_login_policy(limit=2, window_seconds=60.0),
    )
    assert await limiter.allow("dot") is True
    assert await limiter.allow("dot") is True
    assert await limiter.allow("dot") is False
    raw = await redis.hgetall("rl:login:dot")
    assert b"tokens" in raw


@pytest.mark.asyncio
async def test_redis_fail_open_vs_fail_closed() -> None:
    redis = FakeRedis()
    open_limiter = RedisRateLimiter(
        redis=redis,
        policy=default_chat_policy(limit=1, window_seconds=60.0),
    )
    closed_limiter = RedisRateLimiter(
        redis=redis,
        policy=default_login_policy(limit=1, window_seconds=60.0),
    )

    redis.fail_next = RuntimeError("redis down")
    assert await open_limiter.allow("1") is True

    redis.fail_next = RuntimeError("redis down")
    assert await closed_limiter.allow("1") is False


@pytest.mark.asyncio
async def test_build_rate_limiter_memory_vs_redis() -> None:
    memory = build_rate_limiter(default_admin_policy(limit=1))
    assert isinstance(memory, MemoryRateLimiter)
    assert await memory.allow("x") is True
    assert await memory.allow("x") is False

    redis = FakeRedis()
    redis_rl = build_rate_limiter(default_admin_policy(limit=1), redis=redis)
    assert isinstance(redis_rl, RedisRateLimiter)
    assert await redis_rl.allow("x") is True
    assert await redis_rl.allow("x") is False


@pytest.mark.asyncio
async def test_chat_adapters() -> None:
    memory = MemoryChatRateLimiter(max_messages=1, window_seconds=60.0)
    assert await memory.allow(1) is True
    assert await memory.allow(1) is False

    redis = FakeRedis()
    redis_chat = RedisChatRateLimiter(redis=redis, max_messages=1, window_seconds=60)
    assert await redis_chat.allow(3) is True
    assert await redis_chat.allow(3) is False

    wrapped = InfraChatRateLimiter(
        limiter=build_rate_limiter(default_chat_policy(limit=1, window_seconds=60.0))
    )
    assert await wrapped.allow(9) is True
    assert await wrapped.allow(9) is False


@pytest.mark.asyncio
async def test_auth_service_rate_limited() -> None:
    hasher = PasswordHasher()
    repo = MemoryAuthRepository()
    repo.put(
        penguin_id=1,
        username="Dot",
        password_hash=hasher.hash("hunter2"),
        swid="{ABC}",
        nickname="Dot",
        email="dot@times.io",
    )
    redis = FakeRedis()
    presence = PresenceService(redis=redis, world_id="1")
    settings = Settings()
    limiter = build_rate_limiter(
        default_login_policy(limit=1, window_seconds=60.0),
        redis=redis,
    )
    auth = AuthService(
        repo=repo,
        presence=presence,
        worlds=WorldDirectory.from_settings(settings, presence=presence),
        rate_limiter=limiter,
    )
    ok = await auth.authenticate(nick="Dot", password="hunter2", arena="w1")
    assert ok.penguin_id == 1
    with pytest.raises(AuthError) as excinfo:
        await auth.authenticate(nick="Dot", password="hunter2", arena="w1")
    assert excinfo.value.kind is AuthFailureKind.RATE_LIMITED
