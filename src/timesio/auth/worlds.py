"""World directory for login ``l`` world bars (settings + optional Redis pop)."""

from __future__ import annotations

from dataclasses import dataclass

from timesio.auth.dto import WorldEndpoint
from timesio.domain.presence import PresenceService
from timesio.infra.config import Settings


@dataclass
class WorldDirectory:
    """MVP directory: advertise the configured world; enrich population via Redis."""

    settings: Settings
    presence: PresenceService | None = None

    async def list_endpoints(self) -> list[WorldEndpoint]:
        population = 0
        if self.presence is not None:
            population = await self.presence.redis_population()
        return [
            WorldEndpoint(
                world_id=self.settings.world_id,
                name=self.settings.world_name,
                host=self.settings.world_advertise_host,
                port=self.settings.world_port,
                population=population,
                capacity=self.settings.world_capacity,
            )
        ]

    @staticmethod
    def encode_world_bars(endpoints: list[WorldEndpoint]) -> str:
        return "|".join(endpoint.bar_token() for endpoint in endpoints)
