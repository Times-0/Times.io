"""SQLAlchemy mapped class smoke tests (no live DB) — 3NF invariants."""

from __future__ import annotations

from timesio.infra.base import Base
from timesio.infra.models import (
    Ban,
    CoinBalance,
    CoinLedgerEntry,
    Membership,
    Penguin,
    PenguinProfile,
    World,
)


def test_mapped_tables_registered() -> None:
    tables = Base.metadata.tables
    assert "penguins" in tables
    assert "penguin_profiles" in tables
    assert "memberships" in tables
    assert "bans" in tables
    assert "coin_balances" in tables
    assert "coin_ledger" in tables
    assert "worlds" in tables
    assert Penguin.__tablename__ == "penguins"
    assert PenguinProfile.__tablename__ == "penguin_profiles"
    assert Membership.__tablename__ == "memberships"
    assert Ban.__tablename__ == "bans"
    assert CoinBalance.__tablename__ == "coin_balances"
    assert CoinLedgerEntry.__tablename__ == "coin_ledger"
    assert World.__tablename__ == "worlds"


def test_penguins_identity_only_no_demoted_columns() -> None:
    cols = set(Penguin.__table__.c.keys())
    assert cols == {"id", "username", "password_hash", "swid", "email", "created_at"}
    for demoted in (
        "nickname",
        "moderator",
        "is_member",
        "coins_balance",
        "language",
        "color",
        "banned_until",
    ):
        assert demoted not in cols


def test_foreign_keys_point_at_penguins() -> None:
    profile_fk = next(iter(PenguinProfile.__table__.foreign_keys))
    assert profile_fk.column.table.name == "penguins"
    balance_fk = next(iter(CoinBalance.__table__.foreign_keys))
    assert balance_fk.column.table.name == "penguins"
    ledger_fk = next(iter(CoinLedgerEntry.__table__.foreign_keys))
    assert ledger_fk.column.table.name == "penguins"
    membership_fk = next(iter(Membership.__table__.foreign_keys))
    assert membership_fk.column.table.name == "penguins"
    ban_penguin_fks = [
        fk for fk in Ban.__table__.foreign_keys if fk.parent.name == "penguin_id"
    ]
    assert len(ban_penguin_fks) == 1
    assert ban_penguin_fks[0].column.table.name == "penguins"


def test_ledger_uses_reason_code_not_reason() -> None:
    assert "reason_code" in CoinLedgerEntry.__table__.c
    assert "reason" not in CoinLedgerEntry.__table__.c
