"""Bans mapper (typed BanReasonCode) + dry-run fixtures."""

from __future__ import annotations

from datetime import UTC, datetime

import pytest

from timesio.enums import BanReasonCode, MigrationMode
from timesio.migrate.config import MigrationSettings
from timesio.migrate.errors import MigrationError, MigrationFault
from timesio.migrate.mappers.bans import BansMapper
from timesio.migrate.runner import MigrationRunner, build_default_registry
from timesio.migrate.source import MemoryMysqlSource


def _sample_row(**overrides: object) -> dict[str, object]:
    base: dict[str, object] = {
        "id": 44,
        "penguin_id": 103,
        "issued_by_id": 7,
        "notes": "language",
        "starts_at": datetime(2019, 5, 1, 12, 0, tzinfo=UTC),
        "ends_at": datetime(2019, 5, 2, 12, 0, tzinfo=UTC),
        "timeline_type": 1,
    }
    base.update(overrides)
    return base


def test_map_row_typed_manual_reason() -> None:
    mapper = BansMapper(MemoryMysqlSource())
    mapped = mapper.map_row(_sample_row())
    assert mapped.id == 44
    assert mapped.penguin_id == 103
    assert mapped.reason_code == BanReasonCode.MANUAL.value
    assert mapped.issued_by_id == 7
    assert mapped.notes == "language | timeline_type=1"
    preview = mapper.preview(mapped)
    assert preview["reason_code"] == BanReasonCode.MANUAL.value
    assert preview["timeline_type"] == 1


def test_map_row_zero_moderator_becomes_none() -> None:
    mapper = BansMapper(MemoryMysqlSource())
    mapped = mapper.map_row(_sample_row(issued_by_id=0, notes=None, timeline_type=None))
    assert mapped.issued_by_id is None
    assert mapped.notes is None


def test_map_row_requires_starts_at() -> None:
    mapper = BansMapper(MemoryMysqlSource())
    with pytest.raises(MigrationError) as excinfo:
        mapper.map_row(_sample_row(starts_at=None))
    assert excinfo.value.fault is MigrationFault.SOURCE_ROW_INVALID


@pytest.mark.asyncio
async def test_dry_run_bans_entity() -> None:
    source = MemoryMysqlSource({"bans": [_sample_row(), _sample_row(id=45)]})
    settings = MigrationSettings(mode=MigrationMode.DRY_RUN, entities="bans")
    async with MigrationRunner(settings, source=source) as runner:
        report = await runner.run()
    assert report.total_mapped == 2
    assert report.entities[0].entity == "bans"
    assert report.entities[0].samples[0].source_id == 44


def test_registry_exposes_bans() -> None:
    registry = build_default_registry(MemoryMysqlSource())
    assert "bans" in registry
    assert isinstance(registry["bans"], BansMapper)


@pytest.mark.asyncio
async def test_apply_without_target_fails() -> None:
    mapper = BansMapper(MemoryMysqlSource())
    with pytest.raises(MigrationError) as excinfo:
        await mapper.apply_batch([mapper.map_row(_sample_row())])
    assert excinfo.value.fault is MigrationFault.APPLY_WITHOUT_TARGET
