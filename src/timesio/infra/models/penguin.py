"""Penguin account / profile mapped table."""

from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import Boolean, DateTime, Integer, String, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from timesio.infra.base import Base

if TYPE_CHECKING:
    from timesio.infra.models.economy import CoinLedgerEntry


class Penguin(Base):
    """System-of-record penguin row (Argon2id secrets; no MD5)."""

    __tablename__ = "penguins"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    username: Mapped[str] = mapped_column(String(32), unique=True, nullable=False)
    nickname: Mapped[str] = mapped_column(String(32), nullable=False)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    swid: Mapped[str] = mapped_column(String(40), unique=True, nullable=False)
    email: Mapped[str | None] = mapped_column(String(255), nullable=True)
    moderator: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    is_member: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    coins_balance: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    language: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    color: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    banned_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    ledger_entries: Mapped[list[CoinLedgerEntry]] = relationship(
        back_populates="penguin",
        cascade="all, delete-orphan",
    )

    def __repr__(self) -> str:
        return f"Penguin(id={self.id!r}, username={self.username!r})"
