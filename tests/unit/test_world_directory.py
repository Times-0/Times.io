"""WorldDirectory catalog port + settings fallback."""

from __future__ import annotations

import pytest

from timesio.auth.dto import WorldEndpoint
from timesio.auth.worlds import MemoryWorldCatalog, WorldDirectory
from timesio.domain.presence import PresenceService
from timesio.infra.config import Settings
from timesio.infra.redis import FakeRedis


@pytest.mark.asyncio
async def test_from_settings_catalog_and_population() -> None:
    settings = Settings()
    redis = FakeRedis()
    presence = PresenceService(redis=redis, world_id=settings.world_id)
    await presence.join_world(1)
    directory = WorldDirectory.from_settings(settings, presence=presence)
    endpoints = await directory.list_endpoints()
    assert len(endpoints) == 1
    assert endpoints[0].world_id == settings.world_id
    assert endpoints[0].population == 1
    bars = WorldDirectory.encode_world_bars(endpoints)
    assert settings.world_name in bars
    assert settings.world_id in bars


@pytest.mark.asyncio
async def test_memory_catalog_multi_world() -> None:
    catalog = MemoryWorldCatalog(
        worlds=[
            WorldEndpoint(
                world_id="1",
                name="Alpha",
                host="127.0.0.1",
                port=9875,
                population=0,
            ),
            WorldEndpoint(
                world_id="2",
                name="Beta",
                host="127.0.0.1",
                port=9876,
                population=0,
            ),
        ]
    )
    directory = WorldDirectory(catalog=catalog)
    endpoints = await directory.list_endpoints()
    bars = WorldDirectory.encode_world_bars(endpoints)
    assert "1,Alpha," in bars
    assert "2,Beta," in bars
