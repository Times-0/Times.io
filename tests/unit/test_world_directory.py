"""WorldDirectory catalog port + Postgres worlds registry."""

from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from dataclasses import dataclass, field
from typing import Any

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from timesio.auth.dto import WorldEndpoint
from timesio.auth.worlds import MemoryWorldCatalog, PostgresWorldCatalog, WorldDirectory
from timesio.domain.presence import PresenceService
from timesio.infra.config import Settings
from timesio.infra.models.world import World
from timesio.infra.redis import FakeRedis


@dataclass
class _ScalarResult:
    rows: list[World]

    def all(self) -> list[World]:
        return list(self.rows)


@dataclass
class _ExecuteResult:
    rows: list[World]

    def scalars(self) -> _ScalarResult:
        return _ScalarResult(self.rows)


@dataclass
class _FakeSession:
    rows: list[World]

    async def execute(self, _statement: Any) -> _ExecuteResult:
        return _ExecuteResult(self.rows)


@dataclass
class _WorldsPostgres:
    """Minimal PostgresPort stand-in that returns fixed ``World`` rows."""

    rows: list[World] = field(default_factory=list)

    @asynccontextmanager
    async def session(self) -> AsyncIterator[AsyncSession]:
        yield _FakeSession(self.rows)  # type: ignore[misc]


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


@pytest.mark.asyncio
async def test_postgres_catalog_reads_worlds_when_present() -> None:
    settings = Settings(world_id="1", world_name="SettingsWorld")
    redis = FakeRedis()
    presence = PresenceService(redis=redis, world_id="blizzard")
    await presence.join_world(7)
    postgres = _WorldsPostgres(
        rows=[
            World(id="blizzard", name="Blizzard", host="127.0.0.1", port=9875, capacity=300),
            World(id="frostbite", name="Frostbite", host="127.0.0.1", port=9876, capacity=200),
        ]
    )
    directory = WorldDirectory.from_postgres(postgres, settings, presence=presence)

    endpoints = await directory.list_endpoints()
    assert [e.world_id for e in endpoints] == ["blizzard", "frostbite"]
    assert endpoints[0].name == "Blizzard"
    assert endpoints[0].population == 1
    assert endpoints[1].population == 0
    assert "SettingsWorld" not in {e.name for e in endpoints}


@pytest.mark.asyncio
async def test_postgres_catalog_empty_falls_back_to_settings() -> None:
    settings = Settings(world_id="1", world_name="Times")
    directory = WorldDirectory.from_postgres(
        _WorldsPostgres(rows=[]),
        settings,
        presence=None,
    )
    endpoints = await directory.list_endpoints()
    assert len(endpoints) == 1
    assert endpoints[0].world_id == "1"
    assert endpoints[0].name == "Times"
    assert endpoints[0].population == 0


@pytest.mark.asyncio
async def test_postgres_world_catalog_direct() -> None:
    settings = Settings(world_id="9", world_name="Fallback")
    catalog = PostgresWorldCatalog(
        postgres=_WorldsPostgres(rows=[]),
        settings=settings,
    )
    worlds = await catalog.list_worlds()
    assert len(worlds) == 1
    assert worlds[0].world_id == "9"
