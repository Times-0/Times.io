"""Friendships / buddies mapper (SWID-resolved edges) + dry-run fixtures."""

from __future__ import annotations

from datetime import UTC, datetime

import pytest

from timesio.enums import FriendshipStatus, MigrationMode
from timesio.migrate.config import MigrationSettings
from timesio.migrate.errors import MigrationError, MigrationFault
from timesio.migrate.mappers.friendships import FriendshipsMapper
from timesio.migrate.mappers.inventory import InventoryMapper
from timesio.migrate.runner import MigrationRunner, build_default_registry
from timesio.migrate.source import MemoryMysqlSource


def _sample_row(**overrides: object) -> dict[str, object]:
    base: dict[str, object] = {
        "penguin_id": 103,
        "friend_id": 200,
        "created_at": datetime(2020, 3, 4, tzinfo=UTC),
        "is_bff": 1,
    }
    base.update(overrides)
    return base


def test_map_row_accepted_buddy() -> None:
    mapper = FriendshipsMapper(MemoryMysqlSource())
    mapped = mapper.map_row(_sample_row())
    assert mapped.penguin_id == 103
    assert mapped.friend_id == 200
    assert mapped.status_code == FriendshipStatus.ACCEPTED.value
    assert mapped.is_bff is True
    preview = mapper.preview(mapped)
    assert preview["bff_persisted"] is False
    assert preview["is_bff"] is True


def test_map_row_rejects_self_friend() -> None:
    mapper = FriendshipsMapper(MemoryMysqlSource())
    with pytest.raises(MigrationError) as excinfo:
        mapper.map_row(_sample_row(friend_id=103))
    assert excinfo.value.fault is MigrationFault.SOURCE_ROW_INVALID


@pytest.mark.asyncio
async def test_dry_run_friendships_entity() -> None:
    source = MemoryMysqlSource(
        {
            "friends": [
                _sample_row(),
                _sample_row(friend_id=201, is_bff=0),
            ]
        }
    )
    settings = MigrationSettings(mode=MigrationMode.DRY_RUN, entities="friendships")
    async with MigrationRunner(settings, source=source) as runner:
        report = await runner.run()
    assert report.total_mapped == 2
    assert report.entities[0].entity == "friendships"
    assert report.entities[0].samples[0].source_id == "103:200"


def test_registry_exposes_adjacent_mappers() -> None:
    registry = build_default_registry(MemoryMysqlSource())
    assert set(registry) >= {
        "penguins",
        "inventory",
        "assets",
        "igloo_homes",
        "igloo_placements",
        "friendships",
        "avatars",
        "coins",
        "bans",
        "ignores",
        "friendship_requests",
    }
    assert isinstance(registry["inventory"], InventoryMapper)
    assert isinstance(registry["friendships"], FriendshipsMapper)


@pytest.mark.asyncio
async def test_apply_without_target_fails() -> None:
    mapper = FriendshipsMapper(MemoryMysqlSource())
    with pytest.raises(MigrationError) as excinfo:
        await mapper.apply_batch([mapper.map_row(_sample_row())])
    assert excinfo.value.fault is MigrationFault.APPLY_WITHOUT_TARGET
