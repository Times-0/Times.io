"""Pydantic boundary DTOs for auth / world directory."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field

from timesio.enums import Capability
from timesio.moderation import BanRecord


class WorldEndpoint(BaseModel):
    """One world the login gateway may advertise (host:port registry shape)."""

    model_config = ConfigDict(frozen=True)

    world_id: str
    name: str
    host: str
    port: int = Field(ge=1, le=65535)
    population: int = Field(default=0, ge=0)
    capacity: int = Field(default=200, ge=1)

    def bar_token(self) -> str:
        """Single world-bar token: ``id,name,host,port,population``."""
        return (
            f"{self.world_id},{self.name},{self.host},{self.port},{self.population}"
        )


class AuthSuccess(BaseModel):
    """Result of a successful credential check before confirm mint."""

    model_config = ConfigDict(frozen=True)

    penguin_id: int
    username: str
    swid: str
    email: str | None = None
    capability: Capability
    active_ban: BanRecord | None = None
