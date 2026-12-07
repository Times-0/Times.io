"""Presence façade over FakeRedis."""

from __future__ import annotations

import pytest

from timesio.domain.presence import PresenceService
from timesio.infra.redis import FakeRedis


@pytest.mark.asyncio
async def test_online_lock_and_confirm_consume() -> None:
    redis = FakeRedis()
    presence = PresenceService(redis=redis, world_id="1")

    assert await presence.set_online(10) is True
    assert await presence.set_online(10) is False

    await presence.mint_confirm(10, "tok-1")
    assert await presence.consume_confirm(10, "bad") is False
    assert await presence.consume_confirm(10, "tok-1") is True
    assert await presence.consume_confirm(10, "tok-1") is False  # single-use

    await presence.clear_online(10)
    assert await presence.set_online(10) is True
