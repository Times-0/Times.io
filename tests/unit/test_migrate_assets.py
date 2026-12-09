"""Assets mapper + dry-run fixtures (furniture / floor / igloo / location)."""

from __future__ import annotations

from datetime import UTC, datetime

import pytest

from timesio.enums import MigrationMode, TimelineAssetKind
from timesio.migrate.config import MigrationSettings
from timesio.migrate.errors import MigrationError, MigrationFault
from timesio.migrate.mappers.assets import AssetsMapper
from timesio.migrate.runner import MigrationRunner
from timesio.migrate.source import MemoryMysqlSource


def _sample_row(**overrides: object) -> dict[str, object]:
    base: dict[str, object] = {
        "penguin_id": 103,
        "item": 721,
        "type": "f",
        "quantity": 2,
        "acquired_at": datetime(2019, 5, 1, tzinfo=UTC),
    }
    base.update(overrides)
    return base


def test_map_furniture_keeps_quantity() -> None:
    mapper = AssetsMapper(MemoryMysqlSource())
    mapped = mapper.map_row(_sample_row())
    assert mapped.kind is TimelineAssetKind.FURNITURE
    assert mapped.catalog_id == 721
    assert mapped.quantity == 2
    assert mapped.source_id == "103:f:721"


def test_map_set_assets_coerce_quantity() -> None:
    mapper = AssetsMapper(MemoryMysqlSource())
    igloo = mapper.map_row(_sample_row(type="i", item=1, quantity=3))
    assert igloo.kind is TimelineAssetKind.IGLOO
    assert igloo.quantity == 1
    floor = mapper.map_row(_sample_row(type="fl", item=5, quantity=1))
    assert floor.kind is TimelineAssetKind.FLOOR
    loc = mapper.map_row(_sample_row(type="l", item=9, quantity=1))
    assert loc.kind is TimelineAssetKind.LOCATION


def test_map_rejects_unknown_type() -> None:
    mapper = AssetsMapper(MemoryMysqlSource())
    with pytest.raises(MigrationError) as excinfo:
        mapper.map_row(_sample_row(type="zz"))
    assert excinfo.value.fault is MigrationFault.SOURCE_ROW_INVALID


@pytest.mark.asyncio
async def test_dry_run_assets_entity() -> None:
    source = MemoryMysqlSource(
        {
            "assets": [
                _sample_row(),
                _sample_row(type="i", item=1, quantity=1),
                _sample_row(type="fl", item=2, quantity=1),
            ]
        }
    )
    settings = MigrationSettings(mode=MigrationMode.DRY_RUN, entities="assets")
    async with MigrationRunner(settings, source=source) as runner:
        report = await runner.run()
    assert report.total_mapped == 3
    assert report.entities[0].entity == "assets"
    kinds = {sample.preview["kind"] for sample in report.entities[0].samples}
    assert kinds == {"f", "i", "fl"}


@pytest.mark.asyncio
async def test_apply_without_target_fails() -> None:
    mapper = AssetsMapper(MemoryMysqlSource())
    with pytest.raises(MigrationError) as excinfo:
        await mapper.apply_batch([mapper.map_row(_sample_row())])
    assert excinfo.value.fault is MigrationFault.APPLY_WITHOUT_TARGET
