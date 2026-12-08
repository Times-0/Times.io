"""Presence façade over FakeRedis (locks, confirm, users set)."""

from __future__ import annotations

import pytest

from timesio.domain.presence import PresenceService
from timesio.enums import Capability, RedisKeyPrefix
from timesio.infra.redis import FakeRedis


@pytest.mark.asyncio
async def test_online_lock_and_confirm_consume() -> None:
    redis = FakeRedis()
    presence = PresenceService(redis=redis, world_id="1")

    assert await presence.set_online(10) is True
    assert await presence.set_online(10) is False

    await presence.mint_confirm(10, "tok-1", capability=Capability.AS2)
    assert await presence.consume_confirm(10, "bad") is None
    assert await presence.consume_confirm(10, "tok-1") is Capability.AS2
    assert await presence.consume_confirm(10, "tok-1") is None  # single-use

    await presence.clear_online(10)
    assert await presence.set_online(10) is True
    assert await redis.get(f"{RedisKeyPrefix.CONFIRM.value}:10") is None


@pytest.mark.asyncio
async def test_world_users_set_and_reconcile() -> None:
    redis = FakeRedis()
    presence = PresenceService(redis=redis, world_id="7")
    assert await presence.join_world(1) is True
    assert await presence.join_world(1) is False
    assert await presence.join_world(2) is True
    assert await presence.redis_population() == 2
    assert await presence.reconcile_population({1, 3}) == 2
    assert await redis.scard(f"{RedisKeyPrefix.USERS.value}:7") == 2
    await presence.leave_world(1)
    assert await presence.redis_population() == 1


@pytest.mark.asyncio
async def test_get_place_and_member_of_world() -> None:
    redis = FakeRedis()
    presence = PresenceService(redis=redis, world_id="w1")
    assert await presence.get_place(5) is None
    assert await presence.is_online(5) is False

    await presence.join_world(5)
    assert await presence.get_place(5) == "w1"
    assert await presence.member_of_world(5, "w1") is True
    assert await presence.member_of_world(5, "other") is False

    await presence.set_place(5, "814")
    assert await presence.get_place(5) == "814"
    assert await redis.get(f"{RedisKeyPrefix.ONLINE.value}:5") == b"814"
