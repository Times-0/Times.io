"""Clothing / award item ownership (inventory set)."""

from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import DateTime, ForeignKey, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from timesio.infra.base import Base

if TYPE_CHECKING:
    from timesio.infra.models.item import Item
    from timesio.infra.models.penguin import Penguin


class InventoryEntry(Base):
    """One owned catalog item for a penguin."""

    __tablename__ = "inventory"

    penguin_id: Mapped[int] = mapped_column(
        ForeignKey("penguins.id", ondelete="CASCADE"),
        primary_key=True,
    )
    item_id: Mapped[int] = mapped_column(
        ForeignKey("items.id", ondelete="CASCADE"),
        primary_key=True,
    )
    acquired_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    penguin: Mapped[Penguin] = relationship(back_populates="inventory")
    item: Mapped[Item] = relationship()

    def __repr__(self) -> str:
        return f"InventoryEntry(penguin_id={self.penguin_id!r}, item_id={self.item_id!r})"
