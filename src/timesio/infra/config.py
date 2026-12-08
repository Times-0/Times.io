"""Typed process configuration (env / dotenv via pydantic-settings)."""

from __future__ import annotations

from typing import Annotated, Literal

from pydantic import AfterValidator, Field, TypeAdapter
from pydantic_settings import BaseSettings, SettingsConfigDict

from timesio.enums import ClientMode, SyncMode


def _async_postgres_dsn(value: str) -> str:
    if not value.startswith("postgresql+asyncpg://"):
        raise ValueError("postgres_dsn must use postgresql+asyncpg://")
    # Require host + db path shape.
    rest = value.removeprefix("postgresql+asyncpg://")
    if "/" not in rest or rest.endswith("/"):
        raise ValueError("postgres_dsn must include a database name")
    return value


def _redis_url(value: str) -> str:
    if not (value.startswith("redis://") or value.startswith("rediss://")):
        raise ValueError("redis_url must start with redis:// or rediss://")
    return value


AsyncPostgresDsn = Annotated[str, AfterValidator(_async_postgres_dsn)]
RedisUrl = Annotated[str, AfterValidator(_redis_url)]

_postgres_adapter: TypeAdapter[AsyncPostgresDsn] = TypeAdapter(AsyncPostgresDsn)
_redis_adapter: TypeAdapter[RedisUrl] = TypeAdapter(RedisUrl)


class Settings(BaseSettings):
    """Process-wide settings. Postgres SoR + Redis hot plane are required seats."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    client_mode: ClientMode = ClientMode.CROSS
    sync_mode: SyncMode = SyncMode.DB_LISTEN

    postgres_dsn: AsyncPostgresDsn = Field(
        default="postgresql+asyncpg://timesio:timesio@localhost:5432/timesio",
        description="SQLAlchemy async DSN for Postgres system of record",
    )
    redis_url: RedisUrl = Field(
        default="redis://localhost:6379/0",
        description="redis.asyncio URL for presence, tokens, pub/sub",
    )

    login_host: str = "0.0.0.0"
    login_port: int = Field(default=6112, ge=1, le=65535)
    world_host: str = "0.0.0.0"
    world_port: int = Field(default=9875, ge=1, le=65535)
    admin_host: str = "0.0.0.0"
    admin_port: int = Field(default=8080, ge=1, le=65535)
    world_id: str = "1"
    world_name: str = "Times"
    world_capacity: int = Field(default=200, ge=1)
    outbound_queue_size: int = Field(default=256, ge=8)

    idle_timeout_seconds: float = Field(default=70.0, gt=0)
    api_version: Literal[153] = 153
    default_room_ext_id: int = Field(default=100, ge=1)  # town

    def validated_postgres_dsn(self) -> str:
        return _postgres_adapter.validate_python(self.postgres_dsn)

    def validated_redis_url(self) -> str:
        return _redis_adapter.validate_python(self.redis_url)
