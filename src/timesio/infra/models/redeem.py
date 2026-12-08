"""Redemption codes, awards, and per-penguin redemption history."""

from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Integer,
    PrimaryKeyConstraint,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from timesio.infra.base import Base

if TYPE_CHECKING:
    from timesio.infra.models.penguin import Penguin


class RedemptionCode(Base):
    """One promotional / catalog redemption code definition."""

    __tablename__ = "redemption_codes"
    __table_args__ = (
        UniqueConstraint("code", name="uq_redemption_codes_code"),
        CheckConstraint("coins >= 0", name="ck_redemption_codes_coins"),
        CheckConstraint(
            "max_uses IS NULL OR max_uses >= 1",
            name="ck_redemption_codes_max_uses",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    code: Mapped[str] = mapped_column(String(64), nullable=False)
    type_code: Mapped[str] = mapped_column(String(32), nullable=False, default="STANDARD")
    coins: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    max_uses: Mapped[int | None] = mapped_column(Integer, nullable=True)
    expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )

    awards: Mapped[list[RedemptionCodeItem]] = relationship(
        "RedemptionCodeItem",
        back_populates="code_row",
        cascade="all, delete-orphan",
    )

    def __repr__(self) -> str:
        return f"RedemptionCode(id={self.id!r}, code={self.code!r}, type={self.type_code!r})"


class RedemptionCodeItem(Base):
    """Clothing / award item granted by a redemption code."""

    __tablename__ = "redemption_code_items"
    __table_args__ = (
        PrimaryKeyConstraint("code_id", "item_id", name="pk_redemption_code_items"),
        CheckConstraint("item_id >= 1", name="ck_redemption_code_items_item_id"),
    )

    code_id: Mapped[int] = mapped_column(
        ForeignKey("redemption_codes.id", ondelete="CASCADE"),
        nullable=False,
    )
    item_id: Mapped[int] = mapped_column(Integer, nullable=False)

    code_row: Mapped[RedemptionCode] = relationship(back_populates="awards")

    def __repr__(self) -> str:
        return f"RedemptionCodeItem(code_id={self.code_id!r}, item_id={self.item_id!r})"


class PenguinRedemptionCode(Base):
    """Penguin ↔ code redemption edge (one redeem per penguin per code)."""

    __tablename__ = "penguin_redemption_codes"
    __table_args__ = (
        PrimaryKeyConstraint("penguin_id", "code_id", name="pk_penguin_redemption_codes"),
    )

    penguin_id: Mapped[int] = mapped_column(
        ForeignKey("penguins.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    code_id: Mapped[int] = mapped_column(
        ForeignKey("redemption_codes.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    redeemed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )

    penguin: Mapped[Penguin] = relationship()

    def __repr__(self) -> str:
        return (
            f"PenguinRedemptionCode(penguin_id={self.penguin_id!r}, code_id={self.code_id!r})"
        )


class PenguinRedemptionBook(Base):
    """Penguin ↔ redeemed treasure / redemption-book id (join-redeem list)."""

    __tablename__ = "penguin_redemption_books"
    __table_args__ = (
        PrimaryKeyConstraint("penguin_id", "book_id", name="pk_penguin_redemption_books"),
        CheckConstraint("book_id >= 1", name="ck_penguin_redemption_books_book_id"),
    )

    penguin_id: Mapped[int] = mapped_column(
        ForeignKey("penguins.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    book_id: Mapped[int] = mapped_column(Integer, nullable=False)
    redeemed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)

    penguin: Mapped[Penguin] = relationship()

    def __repr__(self) -> str:
        return (
            f"PenguinRedemptionBook(penguin_id={self.penguin_id!r}, book_id={self.book_id!r})"
        )
