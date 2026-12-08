"""Typed process configuration (env / dotenv via pydantic-settings)."""

from __future__ import annotations

from typing import Literal

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

from timesio.enums import ClientMode, SyncMode


class Settings(BaseSettings):
    """Process-wide settings. Postgres SoR + Redis hot plane are required seats."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    client_mode: ClientMode = ClientMode.CROSS
    sync_mode: SyncMode = SyncMode.DB_LISTEN

    postgres_dsn: str = Field(
        default="postgresql+asyncpg://timesio:timesio@localhost:5432/timesio",
        description="SQLAlchemy async DSN for Postgres system of record",
    )
    redis_url: str = Field(
        default="redis://localhost:6379/0",
        description="redis.asyncio URL for presence, tokens, pub/sub",
    )

    login_host: str = "0.0.0.0"
    login_port: int = Field(default=6112, ge=1, le=65535)
    world_host: str = "0.0.0.0"
    world_port: int = Field(default=9875, ge=1, le=65535)
    world_id: str = "1"
    world_name: str = "Times"
    world_capacity: int = Field(default=200, ge=1)

    idle_timeout_seconds: float = Field(default=70.0, gt=0)
    api_version: Literal[153] = 153
    default_room_ext_id: int = Field(default=100, ge=1)  # town

    @field_validator("postgres_dsn")
    @classmethod
    def _postgres_must_be_async(cls, value: str) -> str:
        if not value.startswith("postgresql+asyncpg://"):
            raise ValueError("postgres_dsn must use postgresql+asyncpg://")
        return value

    @field_validator("redis_url")
    @classmethod
    def _redis_url_scheme(cls, value: str) -> str:
        if not (value.startswith("redis://") or value.startswith("rediss://")):
            raise ValueError("redis_url must start with redis:// or rediss://")
        return value
