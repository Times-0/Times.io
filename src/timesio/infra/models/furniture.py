"""Furniture catalog + ownership."""

from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import Boolean, DateTime, ForeignKey, Integer, String, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from timesio.infra.base import Base

if TYPE_CHECKING:
    from timesio.infra.models.penguin import Penguin


class FurnitureType(Base):
    """Igloo furniture catalog row."""

    __tablename__ = "furniture_types"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=False)
    name: Mapped[str] = mapped_column(String(64), nullable=False)
    cost: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    member_only: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    max_quantity: Mapped[int | None] = mapped_column(Integer, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )

    def __repr__(self) -> str:
        return f"FurnitureType(id={self.id!r}, name={self.name!r})"


class OwnedFurniture(Base):
    """Penguin ownership of furniture with quantity."""

    __tablename__ = "owned_furniture"

    penguin_id: Mapped[int] = mapped_column(
        ForeignKey("penguins.id", ondelete="CASCADE"),
        primary_key=True,
    )
    furniture_type_id: Mapped[int] = mapped_column(
        ForeignKey("furniture_types.id", ondelete="CASCADE"),
        primary_key=True,
    )
    quantity: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    acquired_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    penguin: Mapped[Penguin] = relationship()
    furniture_type: Mapped[FurnitureType] = relationship()

    def __repr__(self) -> str:
        return (
            f"OwnedFurniture(penguin_id={self.penguin_id!r}, "
            f"furniture_type_id={self.furniture_type_id!r}, quantity={self.quantity!r})"
        )
