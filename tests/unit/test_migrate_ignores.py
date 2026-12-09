"""Ignores → ignore_list mapper + dry-run fixtures."""

from __future__ import annotations

from datetime import UTC, datetime

import pytest

from timesio.enums import MigrationMode
from timesio.migrate.config import MigrationSettings
from timesio.migrate.errors import MigrationError, MigrationFault
from timesio.migrate.mappers.ignores import IgnoresMapper
from timesio.migrate.runner import MigrationRunner, build_default_registry
from timesio.migrate.source import MemoryMysqlSource


def _sample_row(**overrides: object) -> dict[str, object]:
    base: dict[str, object] = {
        "penguin_id": 103,
        "ignore_id": 200,
        "created_at": datetime(2020, 4, 5, tzinfo=UTC),
    }
    base.update(overrides)
    return base


def test_map_row_ignore_edge() -> None:
    mapper = IgnoresMapper(MemoryMysqlSource())
    mapped = mapper.map_row(_sample_row())
    assert mapped.penguin_id == 103
    assert mapped.ignore_id == 200
    preview = mapper.preview(mapped)
    assert preview["ignore_id"] == 200


def test_map_row_rejects_self_ignore() -> None:
    mapper = IgnoresMapper(MemoryMysqlSource())
    with pytest.raises(MigrationError) as excinfo:
        mapper.map_row(_sample_row(ignore_id=103))
    assert excinfo.value.fault is MigrationFault.SOURCE_ROW_INVALID


@pytest.mark.asyncio
async def test_dry_run_ignores_entity() -> None:
    source = MemoryMysqlSource(
        {"ignores": [_sample_row(), _sample_row(ignore_id=201)]}
    )
    settings = MigrationSettings(mode=MigrationMode.DRY_RUN, entities="ignores")
    async with MigrationRunner(settings, source=source) as runner:
        report = await runner.run()
    assert report.total_mapped == 2
    assert report.entities[0].entity == "ignores"
    assert report.entities[0].samples[0].source_id == "103:200"


def test_registry_exposes_ignores() -> None:
    registry = build_default_registry(MemoryMysqlSource())
    assert "ignores" in registry
    assert isinstance(registry["ignores"], IgnoresMapper)


@pytest.mark.asyncio
async def test_apply_without_target_fails() -> None:
    mapper = IgnoresMapper(MemoryMysqlSource())
    with pytest.raises(MigrationError) as excinfo:
        await mapper.apply_batch([mapper.map_row(_sample_row())])
    assert excinfo.value.fault is MigrationFault.APPLY_WITHOUT_TARGET
