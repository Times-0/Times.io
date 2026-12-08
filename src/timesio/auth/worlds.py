"""World directory for login ``l`` world bars (catalog port + Redis pop)."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Protocol

from timesio.auth.dto import WorldEndpoint
from timesio.domain.presence import PresenceService
from timesio.infra.config import Settings


class WorldCatalog(Protocol):
    """Durable or configured world registry (settings today; Postgres later)."""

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

    async def list_endpoints(self) -> list[WorldEndpoint]:
        endpoints = await self.catalog.list_worlds()
        if self.presence is None or not endpoints:
            return endpoints
        population = await self.presence.redis_population()
        # MVP: one Redis users set per process world; stamp onto first endpoint.
        enriched = [endpoints[0].model_copy(update={"population": population})]
        enriched.extend(endpoints[1:])
        return enriched

    @staticmethod
    def encode_world_bars(endpoints: list[WorldEndpoint]) -> str:
        return "|".join(endpoint.bar_token() for endpoint in endpoints)
