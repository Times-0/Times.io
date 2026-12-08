"""Time-bounded membership windows (3NF — not a boolean on penguins)."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import TYPE_CHECKING

from sqlalchemy import BigInteger, DateTime, ForeignKey, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from timesio.infra.base import Base

if TYPE_CHECKING:
    from timesio.infra.models.penguin import Penguin


class Membership(Base):
    """One membership window for a penguin."""

    __tablename__ = "memberships"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    penguin_id: Mapped[int] = mapped_column(
        ForeignKey("penguins.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    starts_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    ends_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    penguin: Mapped[Penguin] = relationship(
        back_populates="memberships",
        foreign_keys=[penguin_id],
    )

    def is_active(self, *, now: datetime | None = None) -> bool:
        current = now if now is not None else datetime.now(UTC)
        if current.tzinfo is None:
            current = current.replace(tzinfo=UTC)
        starts = self.starts_at if self.starts_at.tzinfo else self.starts_at.replace(tzinfo=UTC)
        if starts > current:
            return False
        if self.ends_at is None:
            return True
        ends = self.ends_at if self.ends_at.tzinfo else self.ends_at.replace(tzinfo=UTC)
        return ends > current

    def __repr__(self) -> str:
        return (
            f"Membership(id={self.id!r}, penguin_id={self.penguin_id!r}, "
            f"starts_at={self.starts_at!r}, ends_at={self.ends_at!r})"
        )
