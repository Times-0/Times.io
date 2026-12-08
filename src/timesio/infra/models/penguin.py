"""Penguin identity / auth mapped table (3NF — profile and economy live elsewhere)."""

from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import DateTime, Integer, String, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from timesio.infra.base import Base

if TYPE_CHECKING:
    from timesio.infra.models.ban import Ban
    from timesio.infra.models.economy import CoinBalance, CoinLedgerEntry
    from timesio.infra.models.membership import Membership
    from timesio.infra.models.profile import PenguinProfile


class Penguin(Base):
    """System-of-record penguin identity (Argon2id secrets; no MD5)."""

    __tablename__ = "penguins"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    username: Mapped[str] = mapped_column(String(32), unique=True, nullable=False)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    swid: Mapped[str] = mapped_column(String(40), unique=True, nullable=False)
    email: Mapped[str | None] = mapped_column(String(255), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    profile: Mapped[PenguinProfile | None] = relationship(
        back_populates="penguin",
        uselist=False,
        cascade="all, delete-orphan",
    )
    coin_balance: Mapped[CoinBalance | None] = relationship(
        back_populates="penguin",
        uselist=False,
        cascade="all, delete-orphan",
    )
    ledger_entries: Mapped[list[CoinLedgerEntry]] = relationship(
        back_populates="penguin",
        cascade="all, delete-orphan",
    )
    memberships: Mapped[list[Membership]] = relationship(
        back_populates="penguin",
        cascade="all, delete-orphan",
        foreign_keys="Membership.penguin_id",
    )
    bans: Mapped[list[Ban]] = relationship(
        back_populates="penguin",
        cascade="all, delete-orphan",
        foreign_keys="Ban.penguin_id",
    )

    def __repr__(self) -> str:
        return f"Penguin(id={self.id!r}, username={self.username!r})"
