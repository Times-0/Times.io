"""Igloo homes + placements mappers (active home via penguins.igloo)."""

from __future__ import annotations

import pytest

from timesio.enums import IglooPrivacy, MigrationMode
from timesio.migrate.config import MigrationSettings
from timesio.migrate.errors import MigrationError, MigrationFault
from timesio.migrate.mappers.igloo_homes import IglooHomesMapper
from timesio.migrate.mappers.igloo_placements import IglooPlacementsMapper
from timesio.migrate.runner import MigrationRunner
from timesio.migrate.source import MemoryMysqlSource


def _home_row(**overrides: object) -> dict[str, object]:
    base: dict[str, object] = {
        "source_igloo_id": 26,
        "penguin_id": 103,
        "igloo_type_id": 1,
        "floor_id": 0,
        "music_id": 0,
        "location_id": 1,
        "locked": 1,
    }
    base.update(overrides)
    return base


def _placement_row(**overrides: object) -> dict[str, object]:
    base: dict[str, object] = {
        "source_placement_id": 9001,
        "penguin_id": 103,
        "furniture_type_id": 721,
        "x": 10,
        "y": 20,
        "rotation": 3,
        "frame": 1,
    }
    base.update(overrides)
    return base


def test_map_home_locked_to_friends_privacy() -> None:
    mapper = IglooHomesMapper(MemoryMysqlSource())
    mapped = mapper.map_row(_home_row())
    assert mapped.penguin_id == 103
    assert mapped.source_igloo_id == 26
    assert mapped.floor_id is None
    assert mapped.music_id is None
    assert mapped.location_id == 1
    assert mapped.privacy_code == IglooPrivacy.FRIENDS.value


def test_map_home_open_when_unlocked() -> None:
    mapper = IglooHomesMapper(MemoryMysqlSource())
    mapped = mapper.map_row(_home_row(locked=0, floor_id=4, music_id=12))
    assert mapped.privacy_code == IglooPrivacy.OPEN.value
    assert mapped.floor_id == 4
    assert mapped.music_id == 12


def test_map_placement_layout() -> None:
    mapper = IglooPlacementsMapper(MemoryMysqlSource())
    mapped = mapper.map_row(_placement_row())
    assert mapped.source_id == 9001
    assert mapped.furniture_type_id == 721
    assert mapped.x == 10 and mapped.y == 20
    assert mapped.rotation == 3 and mapped.frame == 1
    # Timeline rotate alias
    aliased = mapper.map_row(
        {
            "source_placement_id": 1,
            "penguin_id": 2,
            "furniture_type_id": 3,
            "rotate": 7,
        }
    )
    assert aliased.rotation == 7


@pytest.mark.asyncio
async def test_dry_run_igloo_entities() -> None:
    source = MemoryMysqlSource(
        {
            "igloos": [_home_row()],
            "igloo_furnitures": [_placement_row(), _placement_row(source_placement_id=9002, x=1)],
        }
    )
    settings = MigrationSettings(
        mode=MigrationMode.DRY_RUN,
        entities="igloo_homes,igloo_placements",
    )
    async with MigrationRunner(settings, source=source) as runner:
        report = await runner.run()

    assert [item.entity for item in report.entities] == ["igloo_homes", "igloo_placements"]
    assert report.entities[0].mapped == 1
    assert report.entities[1].mapped == 2
    assert report.total_written == 0


@pytest.mark.asyncio
async def test_apply_without_target_fails_for_both() -> None:
    home = IglooHomesMapper(MemoryMysqlSource())
    place = IglooPlacementsMapper(MemoryMysqlSource())
    with pytest.raises(MigrationError) as excinfo:
        await home.apply_batch([home.map_row(_home_row())])
    assert excinfo.value.fault is MigrationFault.APPLY_WITHOUT_TARGET
    with pytest.raises(MigrationError) as excinfo:
        await place.apply_batch([place.map_row(_placement_row())])
    assert excinfo.value.fault is MigrationFault.APPLY_WITHOUT_TARGET
