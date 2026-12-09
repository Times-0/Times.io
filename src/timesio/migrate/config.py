"""Pydantic settings for Timeline MySQL source + Times.io Postgres target."""

from __future__ import annotations

from typing import Annotated

from pydantic import AfterValidator, Field, TypeAdapter
from pydantic_settings import BaseSettings, SettingsConfigDict

from timesio.enums import MigrationMode
from timesio.migrate.errors import MigrationError, MigrationFault


def _async_mysql_dsn(value: str) -> str:
    if not value.startswith("mysql+aiomysql://"):
        raise ValueError("source_mysql_dsn must use mysql+aiomysql://")
    rest = value.removeprefix("mysql+aiomysql://")
    if "/" not in rest or rest.endswith("/"):
        raise ValueError("source_mysql_dsn must include a database name")
    return value


def _async_postgres_dsn(value: str) -> str:
    if not value.startswith("postgresql+asyncpg://"):
        raise ValueError("target_postgres_dsn must use postgresql+asyncpg://")
    rest = value.removeprefix("postgresql+asyncpg://")
    if "/" not in rest or rest.endswith("/"):
        raise ValueError("target_postgres_dsn must include a database name")
    return value


AsyncMysqlDsn = Annotated[str, AfterValidator(_async_mysql_dsn)]
AsyncPostgresDsn = Annotated[str, AfterValidator(_async_postgres_dsn)]

_mysql_adapter: TypeAdapter[AsyncMysqlDsn] = TypeAdapter(AsyncMysqlDsn)
_postgres_adapter: TypeAdapter[AsyncPostgresDsn] = TypeAdapter(AsyncPostgresDsn)


class MigrationSettings(BaseSettings):
    """Offline migration DSNs + mode. Defaults favor dry-run safety."""

    model_config = SettingsConfigDict(
        env_prefix="TIMESIO_MIGRATE_",
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    source_mysql_dsn: AsyncMysqlDsn = Field(
        default="mysql+aiomysql://timeline:timeline@localhost:3306/timeline",
        description="SQLAlchemy async DSN for Timeline MySQL source",
    )
    target_postgres_dsn: AsyncPostgresDsn = Field(
        default="postgresql+asyncpg://timesio:timesio@localhost:5432/timesio",
        description="SQLAlchemy async DSN for Times.io Postgres SoR",
    )
    mode: MigrationMode = Field(
        default=MigrationMode.DRY_RUN,
        description="dry_run maps without writes; apply inserts into Postgres",
    )
    batch_size: int = Field(default=500, ge=1, le=10_000)
    entities: str = Field(
        default="penguins",
        description=(
            "Comma-separated entity keys "
            "(penguins, inventory, assets, igloo_homes, igloo_placements, friendships)"
        ),
    )

    def validated_source_mysql_dsn(self) -> str:
        try:
            return _mysql_adapter.validate_python(self.source_mysql_dsn)
        except Exception as exc:  # noqa: BLE001 — wrap as MigrationError
            raise MigrationError(MigrationFault.INVALID_SOURCE_DSN, str(exc)) from exc

    def validated_target_postgres_dsn(self) -> str:
        try:
            return _postgres_adapter.validate_python(self.target_postgres_dsn)
        except Exception as exc:  # noqa: BLE001 — wrap as MigrationError
            raise MigrationError(MigrationFault.INVALID_TARGET_DSN, str(exc)) from exc

    def entity_keys(self) -> tuple[str, ...]:
        return tuple(part.strip() for part in self.entities.split(",") if part.strip())

    @property
    def is_dry_run(self) -> bool:
        return self.mode is MigrationMode.DRY_RUN
