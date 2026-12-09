"""Inventory mapper + dry-run fixtures (memory MySQL; no live DB)."""

from __future__ import annotations

from datetime import UTC, datetime

import pytest

from timesio.enums import MigrationMode
from timesio.migrate.config import MigrationSettings
from timesio.migrate.errors import MigrationError, MigrationFault
from timesio.migrate.mappers.inventory import InventoryMapper
from timesio.migrate.runner import MigrationRunner
from timesio.migrate.source import MemoryMysqlSource


def _sample_row(**overrides: object) -> dict[str, object]:
    base: dict[str, object] = {
        "penguin_id": 103,
        "item_id": 413,
        "acquired_at": datetime(2018, 1, 2, 12, 0, tzinfo=UTC),
    }
    base.update(overrides)
    return base


def test_map_row_preserves_set_ownership() -> None:
    mapper = InventoryMapper(MemoryMysqlSource())
    mapped = mapper.map_row(_sample_row())
    assert mapped.penguin_id == 103
    assert mapped.item_id == 413
    assert mapped.source_id == "103:413"
    assert mapped.acquired_at is not None
    preview = mapper.preview(mapped)
    assert preview["item_id"] == 413
    assert preview["has_acquired_at"] is True


def test_map_row_accepts_timeline_item_alias() -> None:
    mapper = InventoryMapper(MemoryMysqlSource())
    mapped = mapper.map_row({"penguin_id": 1, "item": 2})
    assert mapped.item_id == 2
    assert mapped.acquired_at is None


def test_map_row_rejects_bad_ids() -> None:
    mapper = InventoryMapper(MemoryMysqlSource())
    with pytest.raises(MigrationError) as excinfo:
        mapper.map_row({"penguin_id": 0, "item_id": 1})
    assert excinfo.value.fault is MigrationFault.SOURCE_ROW_INVALID


@pytest.mark.asyncio
async def test_dry_run_inventory_entity() -> None:
    source = MemoryMysqlSource(
        {
            "inventories": [
                _sample_row(),
                _sample_row(item_id=414, acquired_at=None),
            ]
        }
    )
    settings = MigrationSettings(
        mode=MigrationMode.DRY_RUN,
        entities="inventory",
        batch_size=10,
    )
    async with MigrationRunner(settings, source=source) as runner:
        report = await runner.run()

    assert report.total_mapped == 2
    assert report.total_written == 0
    assert report.entities[0].entity == "inventory"
    assert report.entities[0].samples[0].source_id == "103:413"


@pytest.mark.asyncio
async def test_apply_without_target_fails() -> None:
    mapper = InventoryMapper(MemoryMysqlSource(), target=None)
    with pytest.raises(MigrationError) as excinfo:
        await mapper.apply_batch([mapper.map_row(_sample_row())])
    assert excinfo.value.fault is MigrationFault.APPLY_WITHOUT_TARGET
