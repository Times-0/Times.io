"""Pending friendship requests mapper + dry-run fixtures."""

from __future__ import annotations

from datetime import UTC, datetime

import pytest

from timesio.enums import FriendshipStatus, MigrationMode
from timesio.migrate.config import MigrationSettings
from timesio.migrate.errors import MigrationError, MigrationFault
from timesio.migrate.mappers.friendship_requests import FriendshipRequestsMapper
from timesio.migrate.runner import MigrationRunner, build_default_registry
from timesio.migrate.source import MemoryMysqlSource


def _sample_row(**overrides: object) -> dict[str, object]:
    base: dict[str, object] = {
        "penguin_id": 50,
        "friend_id": 103,
        "created_at": datetime(2021, 6, 7, tzinfo=UTC),
    }
    base.update(overrides)
    return base


def test_map_row_pending_edge() -> None:
    mapper = FriendshipRequestsMapper(MemoryMysqlSource())
    mapped = mapper.map_row(_sample_row())
    assert mapped.penguin_id == 50
    assert mapped.friend_id == 103
    assert mapped.status_code == FriendshipStatus.PENDING.value
    preview = mapper.preview(mapped)
    assert preview["status_code"] == FriendshipStatus.PENDING.value


def test_map_row_rejects_self_request() -> None:
    mapper = FriendshipRequestsMapper(MemoryMysqlSource())
    with pytest.raises(MigrationError) as excinfo:
        mapper.map_row(_sample_row(friend_id=50))
    assert excinfo.value.fault is MigrationFault.SOURCE_ROW_INVALID


@pytest.mark.asyncio
async def test_dry_run_friendship_requests_entity() -> None:
    source = MemoryMysqlSource(
        {
            "requests": [
                _sample_row(),
                _sample_row(friend_id=104),
            ]
        }
    )
    settings = MigrationSettings(
        mode=MigrationMode.DRY_RUN,
        entities="friendship_requests",
    )
    async with MigrationRunner(settings, source=source) as runner:
        report = await runner.run()
    assert report.total_mapped == 2
    assert report.entities[0].entity == "friendship_requests"
    assert report.entities[0].samples[0].source_id == "50:103"


def test_registry_exposes_friendship_requests() -> None:
    registry = build_default_registry(MemoryMysqlSource())
    assert "friendship_requests" in registry
    assert isinstance(registry["friendship_requests"], FriendshipRequestsMapper)


@pytest.mark.asyncio
async def test_apply_without_target_fails() -> None:
    mapper = FriendshipRequestsMapper(MemoryMysqlSource())
    with pytest.raises(MigrationError) as excinfo:
        await mapper.apply_batch([mapper.map_row(_sample_row())])
    assert excinfo.value.fault is MigrationFault.APPLY_WITHOUT_TARGET
