"""SQLAlchemy mapped class smoke tests (no live DB)."""

from __future__ import annotations

from timesio.infra.base import Base
from timesio.infra.models import CoinLedgerEntry, Penguin, World


def test_mapped_tables_registered() -> None:
    assert "penguins" in Base.metadata.tables
    assert "coin_ledger" in Base.metadata.tables
    assert "worlds" in Base.metadata.tables
    assert Penguin.__tablename__ == "penguins"
    assert CoinLedgerEntry.__tablename__ == "coin_ledger"
    assert World.__tablename__ == "worlds"
    assert "banned_until" in Penguin.__table__.c
    assert "language" in Penguin.__table__.c
    fk = next(iter(CoinLedgerEntry.__table__.foreign_keys))
    assert fk.column.table.name == "penguins"
