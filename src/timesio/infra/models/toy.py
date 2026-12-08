"""Durable toy-bag / redemption-book ownership."""

from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import DateTime, ForeignKey, PrimaryKeyConstraint, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from timesio.infra.base import Base

if TYPE_CHECKING:
    from timesio.infra.models.penguin import Penguin


class OwnedToy(Base):
    """One toy / redemption-book id in a penguin's toy bag."""

    __tablename__ = "owned_toys"
    __table_args__ = (PrimaryKeyConstraint("penguin_id", "toy_id", name="pk_owned_toys"),)

    penguin_id: Mapped[int] = mapped_column(
        ForeignKey("penguins.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    toy_id: Mapped[int] = mapped_column(nullable=False)
    acquired_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    penguin: Mapped[Penguin] = relationship()

    def __repr__(self) -> str:
        return f"OwnedToy(penguin_id={self.penguin_id!r}, toy_id={self.toy_id!r})"
