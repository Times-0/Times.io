"""Optional live Redis / Postgres smoke (skipped when services unavailable)."""

from __future__ import annotations

import os

import pytest
from sqlalchemy import text

from timesio.domain.presence import PresenceService
from timesio.infra.postgres import AsyncPostgres
from timesio.infra.redis import create_redis

RUN_LIVE = os.environ.get("TIMESIO_LIVE_INFRA", "").lower() in {"1", "true", "yes"}


pytestmark = pytest.mark.skipif(
    not RUN_LIVE,
    reason="Set TIMESIO_LIVE_INFRA=1 with Redis/Postgres available",
)


@pytest.mark.asyncio
async def test_live_redis_presence_roundtrip() -> None:
    url = os.environ.get("TIMESIO_REDIS_URL", "redis://localhost:6379/15")
    client = create_redis(url)
    try:
        presence = PresenceService(redis=client, world_id="ci")
        await presence.leave_world(999001)
        assert await presence.join_world(999001) is True
        assert await presence.redis_population() >= 1
        await presence.leave_world(999001)
    finally:
        await client.aclose()


@pytest.mark.asyncio
async def test_live_postgres_connect_and_select() -> None:
    dsn = os.environ.get(
        "TIMESIO_POSTGRES_DSN",
        "postgresql+asyncpg://timesio:timesio@localhost:5432/timesio",
    )
    pg = AsyncPostgres(dsn)
    try:
        async with pg.session() as session:
            result = await session.execute(text("SELECT 1"))
            assert result.scalar_one() == 1
    finally:
        await pg.dispose()
