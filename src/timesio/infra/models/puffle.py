"""Puffle type catalog + owned puffle instances (feature placeholders)."""

from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import (
    BigInteger,
    Boolean,
    DateTime,
    ForeignKey,
    Integer,
    PrimaryKeyConstraint,
    String,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from timesio.infra.base import Base

if TYPE_CHECKING:
    from timesio.infra.models.penguin import Penguin


class PuffleType(Base):
    """Puffle species / type catalog row."""

    __tablename__ = "puffle_types"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=False)
    name: Mapped[str] = mapped_column(String(64), nullable=False)
    cost: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    member_only: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    max_health: Mapped[int] = mapped_column(Integer, nullable=False, default=100)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )

    def __repr__(self) -> str:
        return f"PuffleType(id={self.id!r}, name={self.name!r})"


class Puffle(Base):
    """Owned puffle instance (care meters + walking flag)."""

    __tablename__ = "puffles"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    penguin_id: Mapped[int] = mapped_column(
        ForeignKey("penguins.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    puffle_type_id: Mapped[int] = mapped_column(
        ForeignKey("puffle_types.id", ondelete="RESTRICT"),
        nullable=False,
    )
    name: Mapped[str] = mapped_column(String(16), nullable=False)
    health: Mapped[int] = mapped_column(Integer, nullable=False, default=100)
    hunger: Mapped[int] = mapped_column(Integer, nullable=False, default=100)
    rest: Mapped[int] = mapped_column(Integer, nullable=False, default=100)
    walked: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    backyard: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    hat: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    has_dug: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    adopted_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    penguin: Mapped[Penguin] = relationship(back_populates="puffles")
    puffle_type: Mapped[PuffleType] = relationship()

    def __repr__(self) -> str:
        return (
            f"Puffle(id={self.id!r}, penguin_id={self.penguin_id!r}, "
            f"puffle_type_id={self.puffle_type_id!r}, name={self.name!r})"
        )


class OwnedPuffleCareItem(Base):
    """Owned puffle care-item stack (food / toy / bath stock)."""

    __tablename__ = "owned_puffle_care_items"
    __table_args__ = (
        PrimaryKeyConstraint("penguin_id", "item_id", name="pk_owned_puffle_care_items"),
    )

    penguin_id: Mapped[int] = mapped_column(
        ForeignKey("penguins.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    item_id: Mapped[int] = mapped_column(Integer, nullable=False)
    quantity: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )

    penguin: Mapped[Penguin] = relationship()

    def __repr__(self) -> str:
        return (
            f"OwnedPuffleCareItem(penguin_id={self.penguin_id!r}, "
            f"item_id={self.item_id!r}, quantity={self.quantity!r})"
        )
