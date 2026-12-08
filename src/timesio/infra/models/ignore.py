"""Durable ignore / block-list edges (classic ``n#`` ignore list)."""

from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, PrimaryKeyConstraint, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from timesio.infra.base import Base

if TYPE_CHECKING:
    from timesio.infra.models.penguin import Penguin


class IgnoreListEntry(Base):
    """Directed ignore edge: owner ``penguin_id`` ignores ``ignore_id``."""

    __tablename__ = "ignore_list"
    __table_args__ = (
        PrimaryKeyConstraint("penguin_id", "ignore_id", name="pk_ignore_list"),
        CheckConstraint("penguin_id <> ignore_id", name="ck_ignore_list_not_self"),
    )

    penguin_id: Mapped[int] = mapped_column(
        ForeignKey("penguins.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    ignore_id: Mapped[int] = mapped_column(
        ForeignKey("penguins.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    penguin: Mapped[Penguin] = relationship(
        foreign_keys=[penguin_id],
    )
    ignored: Mapped[Penguin] = relationship(
        foreign_keys=[ignore_id],
    )

    def __repr__(self) -> str:
        return (
            f"IgnoreListEntry(penguin_id={self.penguin_id!r}, "
            f"ignore_id={self.ignore_id!r})"
        )
