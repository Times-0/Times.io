"""WorldDirectory: Postgres worlds registry with settings fallback."""

from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from dataclasses import dataclass, field
from typing import Any

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from timesio.auth.worlds import WorldDirectory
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
async def test_world_directory_settings_fallback_without_postgres() -> None:
    settings = Settings(
        world_id="9",
        world_name="Fallback",
        world_advertise_host="10.0.0.2",
        world_port=9001,
        world_capacity=50,
    )
    redis = FakeRedis()
    presence = PresenceService(redis=redis, world_id="9")
    await presence.join_world(1)
    directory = WorldDirectory(settings=settings, presence=presence)

    endpoints = await directory.list_endpoints()
    assert len(endpoints) == 1
    endpoint = endpoints[0]
    assert endpoint.world_id == "9"
    assert endpoint.name == "Fallback"
    assert endpoint.host == "10.0.0.2"
    assert endpoint.port == 9001
    assert endpoint.capacity == 50
    assert endpoint.population == 1


@pytest.mark.asyncio
async def test_world_directory_reads_postgres_worlds_when_present() -> None:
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
    directory = WorldDirectory(settings=settings, presence=presence, postgres=postgres)

    endpoints = await directory.list_endpoints()
    assert [e.world_id for e in endpoints] == ["blizzard", "frostbite"]
    assert endpoints[0].name == "Blizzard"
    assert endpoints[0].population == 1  # presence bound to blizzard
    assert endpoints[1].population == 0  # other world: no multi-world pop yet
    assert "SettingsWorld" not in {e.name for e in endpoints}


@pytest.mark.asyncio
async def test_world_directory_empty_postgres_falls_back_to_settings() -> None:
    settings = Settings(world_id="1", world_name="Times")
    directory = WorldDirectory(
        settings=settings,
        presence=None,
        postgres=_WorldsPostgres(rows=[]),
    )
    endpoints = await directory.list_endpoints()
    assert len(endpoints) == 1
    assert endpoints[0].world_id == "1"
    assert endpoints[0].name == "Times"
    assert endpoints[0].population == 0
