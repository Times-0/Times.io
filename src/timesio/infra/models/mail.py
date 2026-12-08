"""Postcard catalog + per-penguin mailbox (3NF)."""

from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import (
    BigInteger,
    Boolean,
    DateTime,
    ForeignKey,
    Integer,
    String,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from timesio.infra.base import Base

if TYPE_CHECKING:
    from timesio.infra.models.penguin import Penguin


class PostcardType(Base):
    """Catalog postcard template (client ``postcard_id`` / type id)."""

    __tablename__ = "postcards"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=False)
    name: Mapped[str] = mapped_column(String(64), nullable=False)
    cost: Mapped[int] = mapped_column(Integer, nullable=False, default=10)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )

    def __repr__(self) -> str:
        return f"PostcardType(id={self.id!r}, name={self.name!r})"


class PenguinMail(Base):
    """One delivered postcard instance in a penguin's mailbox."""

    __tablename__ = "penguin_mail"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    recipient_id: Mapped[int] = mapped_column(
        ForeignKey("penguins.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    sender_id: Mapped[int | None] = mapped_column(
        ForeignKey("penguins.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    postcard_type_id: Mapped[int] = mapped_column(
        ForeignKey("postcards.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    details: Mapped[str] = mapped_column(String(255), nullable=False, default="")
    sender_nickname: Mapped[str] = mapped_column(String(32), nullable=False, default="sys")
    sent_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )
    opened: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)

    recipient: Mapped[Penguin] = relationship(
        back_populates="mail",
        foreign_keys=[recipient_id],
    )
    sender: Mapped[Penguin | None] = relationship(foreign_keys=[sender_id])
    postcard_type: Mapped[PostcardType] = relationship()

    def __repr__(self) -> str:
        return (
            f"PenguinMail(id={self.id!r}, recipient_id={self.recipient_id!r}, "
            f"postcard_type_id={self.postcard_type_id!r})"
        )
