"""World directory for login ``l`` world bars (catalog port + Redis pop)."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Protocol

from sqlalchemy import select

from timesio.auth.dto import WorldEndpoint
from timesio.domain.presence import PresenceService
from timesio.domain.registry import WorldInstance, WorldRegistry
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
    """Advertise worlds for login success bars; enrich via Redis live registry."""

    catalog: WorldCatalog
    presence: PresenceService | None = None
    registry: WorldRegistry | None = None

    @classmethod
    def from_settings(
        cls,
        settings: Settings,
        *,
        presence: PresenceService | None = None,
        registry: WorldRegistry | None = None,
    ) -> WorldDirectory:
        """Convenience: settings catalog + optional presence / registry."""
        return cls(
            catalog=SettingsWorldCatalog(settings),
            presence=presence,
            registry=registry,
        )

    @classmethod
    def from_postgres(
        cls,
        postgres: PostgresPort,
        settings: Settings,
        *,
        presence: PresenceService | None = None,
        registry: WorldRegistry | None = None,
    ) -> WorldDirectory:
        """Postgres ``worlds`` registry with settings fallback when empty."""
        return cls(
            catalog=PostgresWorldCatalog(postgres=postgres, settings=settings),
            presence=presence,
            registry=registry,
        )

    async def list_endpoints(self) -> list[WorldEndpoint]:
        catalog_rows = await self.catalog.list_worlds()
        catalog_by_id = {endpoint.world_id: endpoint for endpoint in catalog_rows}

        if self.registry is not None:
            live = await self.registry.list_instances()
            if live:
                return [
                    self._endpoint_from_live(inst, catalog_by_id.get(inst.world_id))
                    for inst in live
                ]

        if self.presence is None or not catalog_rows:
            return catalog_rows

        population = await self.presence.redis_population()
        enriched: list[WorldEndpoint] = []
        for endpoint in catalog_rows:
            if endpoint.world_id == self.presence.world_id:
                enriched.append(endpoint.model_copy(update={"population": population}))
            elif self.registry is not None:
                pop = await self.registry.population(endpoint.world_id)
                enriched.append(endpoint.model_copy(update={"population": pop}))
            else:
                enriched.append(endpoint)
        return enriched

    @staticmethod
    def _endpoint_from_live(
        instance: WorldInstance,
        catalog: WorldEndpoint | None,
    ) -> WorldEndpoint:
        """Merge live Redis host:port/pop with durable catalog name/capacity."""
        name = instance.name or (catalog.name if catalog is not None else instance.world_id)
        capacity = instance.capacity
        # Prefer durable capacity when register left the default and catalog differs.
        if (
            catalog is not None
            and not instance.name
            and instance.capacity == 200
            and catalog.capacity != 200
        ):
            capacity = catalog.capacity
        return WorldEndpoint(
            world_id=instance.world_id,
            name=name,
            host=instance.host,
            port=instance.port,
            population=instance.population,
            capacity=capacity,
        )

    @staticmethod
    def encode_world_bars(endpoints: list[WorldEndpoint]) -> str:
        return "|".join(endpoint.bar_token() for endpoint in endpoints)
