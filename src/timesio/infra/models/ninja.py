"""Card-Jitsu ninja progress (1:1 with penguins)."""

from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import DateTime, ForeignKey, Integer, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from timesio.infra.base import Base

if TYPE_CHECKING:
    from timesio.infra.models.penguin import Penguin


class NinjaProgress(Base):
    """Durable ninja rank / progress for AS3 player-string fields."""

    __tablename__ = "ninja_progress"

    penguin_id: Mapped[int] = mapped_column(
        ForeignKey("penguins.id", ondelete="CASCADE"),
        primary_key=True,
    )
    rank: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    progress: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )

    penguin: Mapped[Penguin] = relationship(back_populates="ninja_progress")

    def __repr__(self) -> str:
        return (
            f"NinjaProgress(penguin_id={self.penguin_id!r}, "
            f"rank={self.rank!r}, progress={self.progress!r})"
        )
