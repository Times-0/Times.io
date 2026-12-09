"""Coins ledger → coin_ledger + balance mapper + dry-run fixtures."""

from __future__ import annotations

from datetime import UTC, datetime

import pytest

from timesio.enums import CoinLedgerReason, MigrationMode
from timesio.migrate.config import MigrationSettings
from timesio.migrate.errors import MigrationError, MigrationFault
from timesio.migrate.mappers.coins import CoinsMapper, map_coin_reason
from timesio.migrate.runner import MigrationRunner, build_default_registry
from timesio.migrate.source import MemoryMysqlSource


def _sample_row(**overrides: object) -> dict[str, object]:
    base: dict[str, object] = {
        "id": 9001,
        "penguin_id": 103,
        "delta": 500,
        "comment": "Starter grant",
        "created_at": datetime(2018, 1, 2, tzinfo=UTC),
    }
    base.update(overrides)
    return base


@pytest.mark.parametrize(
    ("comment", "expected"),
    [
        ("Starter grant", CoinLedgerReason.STARTER_GRANT),
        ("Game over score", CoinLedgerReason.GAME_SETTLE),
        ("Bought item", CoinLedgerReason.PURCHASE),
        ("Admin adjust", CoinLedgerReason.ADMIN_ADJUST),
        ("Refund shop", CoinLedgerReason.REFUND),
        ("puffle dig treasure", CoinLedgerReason.PUFFLE_DIG),
        ("mystery blob", CoinLedgerReason.OTHER),
        ("", CoinLedgerReason.OTHER),
        (None, CoinLedgerReason.OTHER),
    ],
)
def test_map_coin_reason(comment: object, expected: CoinLedgerReason) -> None:
    assert map_coin_reason(comment) is expected


def test_map_row_ledger_fields() -> None:
    mapper = CoinsMapper(MemoryMysqlSource())
    mapped = mapper.map_row(_sample_row())
    assert mapped.id == 9001
    assert mapped.penguin_id == 103
    assert mapped.delta == 500
    assert mapped.reason_code == CoinLedgerReason.STARTER_GRANT.value
    preview = mapper.preview(mapped)
    assert preview["reason_code"] == CoinLedgerReason.STARTER_GRANT.value
    assert preview["has_comment"] is True


def test_map_row_accepts_transaction_alias() -> None:
    mapper = CoinsMapper(MemoryMysqlSource())
    mapped = mapper.map_row(
        {
            "id": 1,
            "penguin_id": 2,
            "transaction": -50,
            "comment": "Bought furniture",
        }
    )
    assert mapped.delta == -50
    assert mapped.reason_code == CoinLedgerReason.PURCHASE.value


@pytest.mark.asyncio
async def test_dry_run_coins_entity() -> None:
    source = MemoryMysqlSource(
        {
            "coins": [
                _sample_row(),
                _sample_row(id=9002, delta=10, comment="Game settle"),
            ]
        }
    )
    settings = MigrationSettings(mode=MigrationMode.DRY_RUN, entities="coins")
    async with MigrationRunner(settings, source=source) as runner:
        report = await runner.run()
    assert report.total_mapped == 2
    assert report.entities[0].entity == "coins"
    assert report.entities[0].samples[0].source_id == 9001


def test_registry_exposes_coins() -> None:
    registry = build_default_registry(MemoryMysqlSource())
    assert "coins" in registry
    assert isinstance(registry["coins"], CoinsMapper)


@pytest.mark.asyncio
async def test_apply_without_target_fails() -> None:
    mapper = CoinsMapper(MemoryMysqlSource())
    with pytest.raises(MigrationError) as excinfo:
        await mapper.apply_batch([mapper.map_row(_sample_row())])
    assert excinfo.value.fault is MigrationFault.APPLY_WITHOUT_TARGET
