"""Avatars → penguin_profiles outfit mapper + dry-run fixtures."""

from __future__ import annotations

import pytest

from timesio.enums import MigrationMode
from timesio.migrate.config import MigrationSettings
from timesio.migrate.errors import MigrationError, MigrationFault
from timesio.migrate.mappers.avatars import AvatarsMapper
from timesio.migrate.runner import MigrationRunner, build_default_registry
from timesio.migrate.source import MemoryMysqlSource


def _sample_row(**overrides: object) -> dict[str, object]:
    base: dict[str, object] = {
        "penguin_id": 103,
        "nickname": "Peanut",
        "avatar": 0,
        "head": 413,
        "face": 0,
        "neck": 0,
        "feet": 0,
        "hand": 0,
        "body": 0,
        "photo": 0,
        "flag": 502,
        "color": 4,
        "language": 1,
    }
    base.update(overrides)
    return base


def test_map_row_outfit_slots() -> None:
    mapper = AvatarsMapper(MemoryMysqlSource())
    mapped = mapper.map_row(_sample_row())
    assert mapped.penguin_id == 103
    assert mapped.head == 413
    assert mapped.flag == 502
    assert mapped.color == 4
    assert mapped.nickname == "Peanut"
    preview = mapper.preview(mapped)
    assert preview["head"] == 413
    assert preview["flag"] == 502


def test_map_row_rejects_negative_slot() -> None:
    mapper = AvatarsMapper(MemoryMysqlSource())
    with pytest.raises(MigrationError) as excinfo:
        mapper.map_row(_sample_row(head=-1))
    assert excinfo.value.fault is MigrationFault.SOURCE_ROW_INVALID


@pytest.mark.asyncio
async def test_dry_run_avatars_entity() -> None:
    source = MemoryMysqlSource({"avatars": [_sample_row(), _sample_row(penguin_id=104)]})
    settings = MigrationSettings(mode=MigrationMode.DRY_RUN, entities="avatars")
    async with MigrationRunner(settings, source=source) as runner:
        report = await runner.run()
    assert report.total_mapped == 2
    assert report.entities[0].entity == "avatars"
    assert report.entities[0].samples[0].source_id == 103


def test_registry_exposes_avatars() -> None:
    registry = build_default_registry(MemoryMysqlSource())
    assert "avatars" in registry
    assert isinstance(registry["avatars"], AvatarsMapper)


@pytest.mark.asyncio
async def test_apply_without_target_fails() -> None:
    mapper = AvatarsMapper(MemoryMysqlSource())
    with pytest.raises(MigrationError) as excinfo:
        await mapper.apply_batch([mapper.map_row(_sample_row())])
    assert excinfo.value.fault is MigrationFault.APPLY_WITHOUT_TARGET
