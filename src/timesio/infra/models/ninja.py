"""Card-Jitsu ninja progress + owned cards (1:1 / 1:N with penguins)."""

from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import DateTime, ForeignKey, Integer, PrimaryKeyConstraint, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from timesio.infra.base import Base

if TYPE_CHECKING:
    from timesio.infra.models.penguin import Penguin


class NinjaProgress(Base):
    """Durable ninja / elemental ranks for Sensei entry + AS3 player-string fields."""

    __tablename__ = "ninja_progress"

    penguin_id: Mapped[int] = mapped_column(
        ForeignKey("penguins.id", ondelete="CASCADE"),
        primary_key=True,
    )
    rank: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    progress: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    fire_rank: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    fire_progress: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    water_rank: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    water_progress: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    snow_rank: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    snow_progress: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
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


class NinjaCardOwnership(Base):
    """Owned Card-Jitsu card stacks for ``ni#gcd`` stubs."""

    __tablename__ = "ninja_cards"
    __table_args__ = (
        PrimaryKeyConstraint("penguin_id", "card_id", name="pk_ninja_cards"),
    )

    penguin_id: Mapped[int] = mapped_column(
        ForeignKey("penguins.id", ondelete="CASCADE"),
        nullable=False,
    )
    card_id: Mapped[int] = mapped_column(Integer, nullable=False)
    quantity: Mapped[int] = mapped_column(Integer, nullable=False, default=1)

    def __repr__(self) -> str:
        return (
            f"NinjaCardOwnership(penguin_id={self.penguin_id!r}, "
            f"card_id={self.card_id!r}, quantity={self.quantity!r})"
        )
