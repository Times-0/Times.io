"""Typed process configuration (env / dotenv via pydantic-settings)."""

from __future__ import annotations

from typing import Annotated, Literal

from pydantic import AfterValidator, Field, TypeAdapter
from pydantic_settings import BaseSettings, SettingsConfigDict

from timesio.domain.plugin_config import PluginConfig, resolve_plugin_config
from timesio.enums import (
    ClientMode,
    ModerationTimeoutPolicy,
    RateLimitAlgorithm,
    RateLimitFailPolicy,
    SyncMode,
)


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
    world_advertise_host: str = Field(
        default="127.0.0.1",
        description="Host advertised in login world bars (may differ from bind host)",
    )
    world_port: int = Field(default=9875, ge=1, le=65535)
    admin_host: str = "0.0.0.0"
    admin_port: int = Field(default=8080, ge=1, le=65535)
    admin_auth_mode: Literal["stub", "staff"] = Field(
        default="stub",
        description="Admin HTTP auth: stub credentials or Argon2id + staff SoR",
    )
    admin_username: str = Field(
        default="admin",
        description="Stub AdminAuth username (ignored when admin_auth_mode=staff)",
    )
    admin_password: str = Field(
        default="admin",
        description="Stub AdminAuth password (ignored when admin_auth_mode=staff)",
    )
    world_id: str = "1"
    world_name: str = "Times"
    world_capacity: int = Field(default=200, ge=1)
    world_registry_ttl_seconds: int = Field(
        default=60,
        ge=10,
        description="TTL for Redis server:{worldId} host:port registry heartbeats",
    )
    world_registry_heartbeat_seconds: float = Field(
        default=20.0,
        gt=0,
        description="World process heartbeat interval for the Redis host:port registry",
    )
    outbound_queue_size: int = Field(default=256, ge=8)
    login_arenas: str = Field(
        default="w1",
        description="Comma-separated SmartFox login arena values (z=)",
    )
    confirm_ttl_seconds: int = Field(default=900, ge=60)

    idle_timeout_seconds: float = Field(default=70.0, gt=0)
    api_version: Literal[153] = 153
    default_room_ext_id: int = Field(default=100, ge=1)  # town

    chat_enabled: bool = True
    chat_max_length: int = Field(default=96, ge=1, le=512)
    chat_llm_url: str | None = Field(
        default=None,
        description="Optional HTTP moderation API; None uses null LLM (rules only)",
    )
    chat_llm_timeout_seconds: float = Field(default=0.35, gt=0)
    chat_moderation_timeout_policy: ModerationTimeoutPolicy = ModerationTimeoutPolicy.FAIL_OPEN
    chat_rate_limit_max: int = Field(default=5, ge=1)
    chat_rate_limit_window_seconds: float = Field(default=3.0, gt=0)
    chat_rate_limit_algorithm: RateLimitAlgorithm = RateLimitAlgorithm.SLIDING_WINDOW
    chat_rate_limit_fail_policy: RateLimitFailPolicy = RateLimitFailPolicy.FAIL_OPEN

    # Login: token bucket + fail-closed (deny when Redis errors).
    login_rate_limit_max: int = Field(default=5, ge=1)
    login_rate_limit_window_seconds: float = Field(default=60.0, gt=0)
    login_rate_limit_algorithm: RateLimitAlgorithm = RateLimitAlgorithm.TOKEN_BUCKET
    login_rate_limit_fail_policy: RateLimitFailPolicy = RateLimitFailPolicy.FAIL_CLOSED

    # Admin HTTP auth: token bucket + fail-closed.
    admin_rate_limit_max: int = Field(default=10, ge=1)
    admin_rate_limit_window_seconds: float = Field(default=60.0, gt=0)
    admin_rate_limit_algorithm: RateLimitAlgorithm = RateLimitAlgorithm.TOKEN_BUCKET
    admin_rate_limit_fail_policy: RateLimitFailPolicy = RateLimitFailPolicy.FAIL_CLOSED

    # Trusted in-tree plugin enable/list (TI-65). Catalog keys only — no path import.
    plugin_config_path: str | None = Field(
        default=None,
        description="Optional TOML (or YAML if PyYAML installed) plugin enable/list path",
    )
    plugin_modules: str = Field(
        default="",
        description="CSV of in-tree catalog keys to enable (e.g. 'echo'); merges over file",
    )

    def allowed_login_arenas(self) -> frozenset[str]:
        return frozenset(part.strip() for part in self.login_arenas.split(",") if part.strip())

    def validated_postgres_dsn(self) -> str:
        return _postgres_adapter.validate_python(self.postgres_dsn)

    def validated_redis_url(self) -> str:
        return _redis_adapter.validate_python(self.redis_url)

    def resolved_plugin_config(self) -> PluginConfig:
        """Merge ``plugin_config_path`` + ``plugin_modules`` into a PluginConfig."""
        return resolve_plugin_config(
            path=self.plugin_config_path,
            modules_csv=self.plugin_modules,
        )
