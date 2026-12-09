"""Stamp categories, stamp catalog, and penguin stamp book."""

from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import Boolean, DateTime, ForeignKey, Integer, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from timesio.enums import StampDifficulty
from timesio.infra.base import Base

if TYPE_CHECKING:
    from timesio.infra.models.penguin import Penguin


class StampCategory(Base):
    """Stamp book category."""

    __tablename__ = "stamp_categories"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=False)
    name: Mapped[str] = mapped_column(String(64), nullable=False)
    sort_order: Mapped[int] = mapped_column(Integer, nullable=False, default=0)

    stamps: Mapped[list[Stamp]] = relationship(back_populates="category")

    def __repr__(self) -> str:
        return f"StampCategory(id={self.id!r}, name={self.name!r})"


class Stamp(Base):
    """Stamp catalog row."""

    __tablename__ = "stamps"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=False)
    category_id: Mapped[int] = mapped_column(
        ForeignKey("stamp_categories.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    name: Mapped[str] = mapped_column(String(64), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    difficulty_code: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        default=StampDifficulty.EASY.value,
    )
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)

    category: Mapped[StampCategory] = relationship(back_populates="stamps")

    @property
    def difficulty(self) -> StampDifficulty:
        return StampDifficulty(self.difficulty_code)

    def __repr__(self) -> str:
        return f"Stamp(id={self.id!r}, name={self.name!r}, category_id={self.category_id!r})"


class PenguinStamp(Base):
    """Earned stamp book entry."""

    __tablename__ = "penguin_stamps"

    penguin_id: Mapped[int] = mapped_column(
        ForeignKey("penguins.id", ondelete="CASCADE"),
        primary_key=True,
    )
    stamp_id: Mapped[int] = mapped_column(
        ForeignKey("stamps.id", ondelete="CASCADE"),
        primary_key=True,
    )
    earned_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    is_recent: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)

    penguin: Mapped[Penguin] = relationship()
    stamp: Mapped[Stamp] = relationship()

    def __repr__(self) -> str:
        return f"PenguinStamp(penguin_id={self.penguin_id!r}, stamp_id={self.stamp_id!r})"


class StampBookCover(Base):
    """1:1 stamp-book cover theme (color / highlight / pattern / icon)."""

    __tablename__ = "stamp_book_covers"

    penguin_id: Mapped[int] = mapped_column(
        ForeignKey("penguins.id", ondelete="CASCADE"),
        primary_key=True,
    )
    color: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    highlight: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    pattern: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    icon: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )

    penguin: Mapped[Penguin] = relationship()

    def __repr__(self) -> str:
        return (
            f"StampBookCover(penguin_id={self.penguin_id!r}, color={self.color!r}, "
            f"highlight={self.highlight!r}, pattern={self.pattern!r}, icon={self.icon!r})"
        )


class StampBookCoverStamp(Base):
    """Stamp placed on a penguin's stamp-book cover."""

    __tablename__ = "stamp_book_cover_stamps"

    penguin_id: Mapped[int] = mapped_column(
        ForeignKey("penguins.id", ondelete="CASCADE"),
        primary_key=True,
    )
    stamp_id: Mapped[int] = mapped_column(
        ForeignKey("stamps.id", ondelete="CASCADE"),
        primary_key=True,
    )
    x: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    y: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    rotation: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    depth: Mapped[int] = mapped_column(Integer, nullable=False, default=0)

    penguin: Mapped[Penguin] = relationship()
    stamp: Mapped[Stamp] = relationship()

    def __repr__(self) -> str:
        return (
            f"StampBookCoverStamp(penguin_id={self.penguin_id!r}, "
            f"stamp_id={self.stamp_id!r})"
        )


class StampBookCoverItem(Base):
    """Pin/flag or award item placed on a penguin's stamp-book cover."""

    __tablename__ = "stamp_book_cover_items"

    penguin_id: Mapped[int] = mapped_column(
        ForeignKey("penguins.id", ondelete="CASCADE"),
        primary_key=True,
    )
    item_id: Mapped[int] = mapped_column(
        ForeignKey("items.id", ondelete="CASCADE"),
        primary_key=True,
    )
    x: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    y: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    rotation: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    depth: Mapped[int] = mapped_column(Integer, nullable=False, default=0)

    penguin: Mapped[Penguin] = relationship()

    def __repr__(self) -> str:
        return (
            f"StampBookCoverItem(penguin_id={self.penguin_id!r}, item_id={self.item_id!r})"
        )
