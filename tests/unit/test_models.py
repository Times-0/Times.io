"""SQLAlchemy mapped class smoke tests (no live DB)."""

from __future__ import annotations

from timesio.infra.base import Base
from timesio.infra.models import CoinLedgerEntry, Penguin


def test_mapped_tables_registered() -> None:
    assert "penguins" in Base.metadata.tables
    assert "coin_ledger" in Base.metadata.tables
    assert Penguin.__tablename__ == "penguins"
    assert CoinLedgerEntry.__tablename__ == "coin_ledger"
    fk = next(iter(CoinLedgerEntry.__table__.foreign_keys))
    assert fk.column.table.name == "penguins"
