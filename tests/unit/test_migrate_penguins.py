"""Penguin mapper + dry-run framework (memory MySQL; no live DB)."""

from __future__ import annotations

from datetime import UTC, datetime

import pytest

from timesio.enums import MigrationMode, ModeratorLevel
from timesio.migrate.config import MigrationSettings
from timesio.migrate.errors import MigrationError, MigrationFault
from timesio.migrate.legacy import LEGACY_MD5_PREFIX, is_legacy_md5_marker
from timesio.migrate.mappers.penguins import PenguinMapper
from timesio.migrate.runner import MigrationRunner, build_default_registry
from timesio.migrate.source import MemoryMysqlSource

_SAMPLE_PASSWORD = "5f4dcc3b5aa765d61d8327deb882cf99"


def _sample_row(**overrides: object) -> dict[str, object]:
    base: dict[str, object] = {
        "id": 103,
        "username": "test",
        "password": _SAMPLE_PASSWORD,
        "swid": "{3ed9b6d7-fd16-11e8-aad3-00f48d43ccb2}",
        "nickname": "Peanut",
        "email": "peanutlabs@bill.com",
        "created_at": datetime(2017, 2, 21, 18, 30, 0, tzinfo=UTC),
        "moderator": 1,
    }
    base.update(overrides)
    return base


def test_map_row_preserves_identity_and_marks_legacy_password() -> None:
    mapper = PenguinMapper(MemoryMysqlSource())
    mapped = mapper.map_row(_sample_row())
    assert mapped.id == 103
    assert mapped.username == "test"
    assert mapped.nickname == "Peanut"
    assert mapped.moderator == int(ModeratorLevel.MODERATOR)
    assert mapped.email == "peanutlabs@bill.com"
    assert mapped.swid.startswith("{")
    assert is_legacy_md5_marker(mapped.password_hash)
    assert mapped.password_hash.startswith(LEGACY_MD5_PREFIX)
    preview = mapper.preview(mapped)
    assert preview["password_hash_kind"] == "legacy-md5"
    assert "password_hash" not in preview


def test_map_row_generates_swid_and_null_email() -> None:
    mapper = PenguinMapper(MemoryMysqlSource())
    mapped = mapper.map_row(_sample_row(swid="", email="  "))
    assert mapped.swid.startswith("{") and mapped.swid.endswith("}")
    assert mapped.email is None


def test_map_row_rejects_bad_password() -> None:
    mapper = PenguinMapper(MemoryMysqlSource())
    with pytest.raises(MigrationError) as excinfo:
        mapper.map_row(_sample_row(password="plaintext"))
    assert excinfo.value.fault is MigrationFault.LEGACY_PASSWORD_REQUIRED


@pytest.mark.asyncio
async def test_dry_run_runner_maps_without_writes() -> None:
    source = MemoryMysqlSource(
        {
            "penguins": [
                _sample_row(),
                _sample_row(
                    id=104,
                    username="other",
                    nickname="Other",
                    moderator=0,
                    email="",
                ),
            ]
        }
    )
    settings = MigrationSettings(mode=MigrationMode.DRY_RUN, batch_size=1)
    async with MigrationRunner(settings, source=source, target=None) as runner:
        report = await runner.run()

    assert report.mode == MigrationMode.DRY_RUN.value
    assert report.total_mapped == 2
    assert report.total_written == 0
    assert report.entities[0].entity == "penguins"
    assert report.entities[0].dry_run is True
    assert len(report.entities[0].samples) == 2
    assert source.closed is False  # injected sources are not disposed by the runner


@pytest.mark.asyncio
async def test_unknown_entity_raises() -> None:
    source = MemoryMysqlSource()
    settings = MigrationSettings(mode=MigrationMode.DRY_RUN)
    async with MigrationRunner(settings, source=source) as runner:
        with pytest.raises(MigrationError) as excinfo:
            await runner.run(("not_a_real_entity",))
    assert excinfo.value.fault is MigrationFault.UNKNOWN_ENTITY


def test_registry_exposes_penguins() -> None:
    registry = build_default_registry(MemoryMysqlSource())
    assert "penguins" in registry
    assert isinstance(registry["penguins"], PenguinMapper)
    assert "inventory" in registry
    assert "assets" in registry
    assert "friendships" in registry
    assert "avatars" in registry
    assert "coins" in registry
    assert "bans" in registry
    assert "ignores" in registry
    assert "friendship_requests" in registry


@pytest.mark.asyncio
async def test_apply_without_target_fails_on_batch() -> None:
    mapper = PenguinMapper(MemoryMysqlSource(), target=None)
    mapped = mapper.map_row(_sample_row())
    with pytest.raises(MigrationError) as excinfo:
        await mapper.apply_batch([mapped])
    assert excinfo.value.fault is MigrationFault.APPLY_WITHOUT_TARGET
