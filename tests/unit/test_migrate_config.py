"""MigrationSettings DSN + mode validation."""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from timesio.enums import MigrationMode
from timesio.migrate.config import MigrationSettings


def test_defaults_favor_dry_run() -> None:
    settings = MigrationSettings()
    assert settings.mode is MigrationMode.DRY_RUN
    assert settings.is_dry_run is True
    assert settings.entity_keys() == ("penguins",)
    assert settings.batch_size == 500
    assert settings.validated_source_mysql_dsn().startswith("mysql+aiomysql://")
    assert settings.validated_target_postgres_dsn().startswith("postgresql+asyncpg://")


def test_rejects_bad_source_scheme() -> None:
    with pytest.raises(ValidationError):
        MigrationSettings(source_mysql_dsn="mysql://timeline@localhost/timeline")


def test_rejects_bad_target_scheme() -> None:
    with pytest.raises(ValidationError):
        MigrationSettings(target_postgres_dsn="postgresql://timesio@localhost/timesio")


def test_entity_keys_csv() -> None:
    settings = MigrationSettings(entities="penguins,  ,penguins")
    assert settings.entity_keys() == ("penguins", "penguins")
