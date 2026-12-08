"""World directory for login ``l`` world bars (Postgres registry + settings fallback)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from sqlalchemy import select

from timesio.auth.dto import WorldEndpoint
from timesio.domain.presence import PresenceService
from timesio.infra.config import Settings
from timesio.infra.models.world import World

if TYPE_CHECKING:
    from timesio.infra.postgres import PostgresPort


@dataclass
class WorldDirectory:
    """Advertise worlds from Postgres ``worlds`` when rows exist; else Settings.

    Live population always comes from Redis via :class:`PresenceService` when
    present. Empty registry / no DB session falls back to the configured
    single-world settings (dev and unit-test friendly).
    """

    settings: Settings
    presence: PresenceService | None = None
    postgres: PostgresPort | None = None

    async def list_endpoints(self) -> list[WorldEndpoint]:
        rows = await self._load_world_rows()
        if rows:
            return [await self._endpoint_from_world(row) for row in rows]
        return [await self._settings_endpoint()]

    async def _load_world_rows(self) -> list[World]:
        if self.postgres is None:
            return []
        async with self.postgres.session() as session:
            if session is None:
                return []
            result = await session.execute(select(World).order_by(World.id))
            return list(result.scalars().all())

    async def _endpoint_from_world(self, row: World) -> WorldEndpoint:
        population = await self._population_for(row.id)
        return WorldEndpoint(
            world_id=row.id,
            name=row.name,
            host=row.host,
            port=row.port,
            population=population,
            capacity=row.capacity,
        )

    async def _settings_endpoint(self) -> WorldEndpoint:
        population = await self._population_for(self.settings.world_id)
        return WorldEndpoint(
            world_id=self.settings.world_id,
            name=self.settings.world_name,
            host=self.settings.world_advertise_host,
            port=self.settings.world_port,
            population=population,
            capacity=self.settings.world_capacity,
        )

    async def _population_for(self, world_id: str) -> int:
        if self.presence is None:
            return 0
        if world_id != self.presence.world_id:
            # PresenceService is bound to one world process today; other
            # registry rows advertise 0 until multi-world pop queries land.
            return 0
        return await self.presence.redis_population()

    @staticmethod
    def encode_world_bars(endpoints: list[WorldEndpoint]) -> str:
        return "|".join(endpoint.bar_token() for endpoint in endpoints)
