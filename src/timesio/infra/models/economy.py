"""Economy mapped tables (balance cache + append-only coin ledger)."""

from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import BigInteger, DateTime, ForeignKey, Integer, String, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from timesio.enums import CoinLedgerReason
from timesio.infra.base import Base

if TYPE_CHECKING:
    from timesio.infra.models.penguin import Penguin


class CoinBalance(Base):
    """Cached coin balance; ledger rows remain the system of record."""

    __tablename__ = "coin_balances"

    penguin_id: Mapped[int] = mapped_column(
        ForeignKey("penguins.id", ondelete="CASCADE"),
        primary_key=True,
    )
    balance: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )

    penguin: Mapped[Penguin] = relationship(back_populates="coin_balance")

    def __repr__(self) -> str:
        return f"CoinBalance(penguin_id={self.penguin_id!r}, balance={self.balance!r})"


class CoinLedgerEntry(Base):
    """Append-only coin delta; balance cache lives on :class:`CoinBalance`."""

    __tablename__ = "coin_ledger"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    penguin_id: Mapped[int] = mapped_column(
        ForeignKey("penguins.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    delta: Mapped[int] = mapped_column(Integer, nullable=False)
    reason_code: Mapped[str] = mapped_column(String(32), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    penguin: Mapped[Penguin] = relationship(back_populates="ledger_entries")

    @property
    def reason(self) -> CoinLedgerReason:
        return CoinLedgerReason(self.reason_code)

    def __repr__(self) -> str:
        return (
            f"CoinLedgerEntry(id={self.id!r}, penguin_id={self.penguin_id!r}, "
            f"delta={self.delta!r}, reason_code={self.reason_code!r})"
        )
