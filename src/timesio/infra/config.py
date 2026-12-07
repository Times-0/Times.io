"""Typed process configuration (env / dotenv via pydantic-settings)."""

from __future__ import annotations

from enum import StrEnum
from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class ClientMode(StrEnum):
    CROSS = "cross"
    AS2 = "as2"
    AS3 = "as3"


class SyncMode(StrEnum):
    EVENTS = "events"
    DB_LISTEN = "db_listen"
    BOTH = "both"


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
    login_port: int = 6112
    world_host: str = "0.0.0.0"
    world_port: int = 9875
    world_id: str = "1"
    world_name: str = "Times"
    world_capacity: int = 200

    idle_timeout_seconds: float = 70.0
    api_version: Literal[153] = 153
    default_room_ext_id: int = 100  # town
