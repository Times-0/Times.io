"""Ban event table (3NF — history + reason; no denorm banned_until on penguins)."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import TYPE_CHECKING

from sqlalchemy import BigInteger, DateTime, ForeignKey, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from timesio.enums import BanReasonCode
from timesio.infra.base import Base

if TYPE_CHECKING:
    from timesio.infra.models.penguin import Penguin


class Ban(Base):
    """One ban event for a penguin (revocable; wire 601/602 from remaining time)."""

    __tablename__ = "bans"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    penguin_id: Mapped[int] = mapped_column(
        ForeignKey("penguins.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    reason_code: Mapped[str] = mapped_column(String(32), nullable=False)
    issued_by_id: Mapped[int | None] = mapped_column(
        ForeignKey("penguins.id", ondelete="SET NULL"),
        nullable=True,
    )
    starts_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    ends_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    penguin: Mapped[Penguin] = relationship(
        back_populates="bans",
        foreign_keys=[penguin_id],
    )
    issued_by: Mapped[Penguin | None] = relationship(foreign_keys=[issued_by_id])

    @property
    def reason(self) -> BanReasonCode:
        return BanReasonCode(self.reason_code)

    def is_active(self, *, now: datetime | None = None) -> bool:
        if self.revoked_at is not None:
            return False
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
            f"Ban(id={self.id!r}, penguin_id={self.penguin_id!r}, "
            f"reason_code={self.reason_code!r}, ends_at={self.ends_at!r})"
        )
