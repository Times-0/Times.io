"""World directory for login ``l`` world bars (catalog port + Redis pop)."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Protocol

from sqlalchemy import select

from timesio.auth.dto import WorldEndpoint
from timesio.domain.presence import PresenceService
from timesio.infra.config import Settings
from timesio.infra.models.world import World

if TYPE_CHECKING:
    from timesio.infra.postgres import PostgresPort


class WorldCatalog(Protocol):
    """Durable or configured world registry (settings / Postgres / memory)."""

    async def list_worlds(self) -> list[WorldEndpoint]: ...


@dataclass
class SettingsWorldCatalog:
    """Single-world catalog derived from process settings (MVP fallback)."""

    settings: Settings

    async def list_worlds(self) -> list[WorldEndpoint]:
        return [
            WorldEndpoint(
                world_id=self.settings.world_id,
                name=self.settings.world_name,
                host=self.settings.world_advertise_host,
                port=self.settings.world_port,
                population=0,
                capacity=self.settings.world_capacity,
            )
        ]


@dataclass
class MemoryWorldCatalog:
    """In-memory multi-world catalog for tests and future DB-backed swap-in."""

    worlds: list[WorldEndpoint] = field(default_factory=list)

    async def list_worlds(self) -> list[WorldEndpoint]:
        return list(self.worlds)


@dataclass
class PostgresWorldCatalog:
    """Read durable ``worlds`` rows; fall back to settings when empty / no session."""

    postgres: PostgresPort
    settings: Settings

    async def list_worlds(self) -> list[WorldEndpoint]:
        rows = await self._load_world_rows()
        if not rows:
            return await SettingsWorldCatalog(self.settings).list_worlds()
        return [
            WorldEndpoint(
                world_id=row.id,
                name=row.name,
                host=row.host,
                port=row.port,
                population=0,
                capacity=row.capacity,
            )
            for row in rows
        ]

    async def _load_world_rows(self) -> list[World]:
        async with self.postgres.session() as session:
            if session is None:
                return []
            result = await session.execute(select(World).order_by(World.id))
            return list(result.scalars().all())


@dataclass
class WorldDirectory:
    """Advertise worlds for login success bars; enrich population via Redis."""

    catalog: WorldCatalog
    presence: PresenceService | None = None

    @classmethod
    def from_settings(
        cls,
        settings: Settings,
        *,
        presence: PresenceService | None = None,
    ) -> WorldDirectory:
        """Convenience: settings catalog + optional presence population."""
        return cls(catalog=SettingsWorldCatalog(settings), presence=presence)

    @classmethod
    def from_postgres(
        cls,
        postgres: PostgresPort,
        settings: Settings,
        *,
        presence: PresenceService | None = None,
    ) -> WorldDirectory:
        """Postgres ``worlds`` registry with settings fallback when empty."""
        return cls(
            catalog=PostgresWorldCatalog(postgres=postgres, settings=settings),
            presence=presence,
        )

    async def list_endpoints(self) -> list[WorldEndpoint]:
        endpoints = await self.catalog.list_worlds()
        if self.presence is None or not endpoints:
            return endpoints
        population = await self.presence.redis_population()
        # Stamp Redis pop onto the endpoint matching this process world_id;
        # other registry rows stay at 0 until multi-world pop queries land.
        enriched: list[WorldEndpoint] = []
        for endpoint in endpoints:
            if endpoint.world_id == self.presence.world_id:
                enriched.append(endpoint.model_copy(update={"population": population}))
            else:
                enriched.append(endpoint)
        return enriched

    @staticmethod
    def encode_world_bars(endpoints: list[WorldEndpoint]) -> str:
        return "|".join(endpoint.bar_token() for endpoint in endpoints)
