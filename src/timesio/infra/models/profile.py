"""Penguin display / outfit / staff-level profile (1:1 with penguins)."""

from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import DateTime, ForeignKey, Integer, String, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from timesio.infra.base import Base

if TYPE_CHECKING:
    from timesio.infra.models.penguin import Penguin


class PenguinProfile(Base):
    """Display attributes and equipped outfit slots for a penguin."""

    __tablename__ = "penguin_profiles"

    penguin_id: Mapped[int] = mapped_column(
        ForeignKey("penguins.id", ondelete="CASCADE"),
        primary_key=True,
    )
    nickname: Mapped[str] = mapped_column(String(32), nullable=False)
    language: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    color: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    head: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    face: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    neck: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    body: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    hand: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    feet: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    flag: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    photo: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    avatar: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    moderator: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )

    penguin: Mapped[Penguin] = relationship(back_populates="profile")

    def __repr__(self) -> str:
        return (
            f"PenguinProfile(penguin_id={self.penguin_id!r}, nickname={self.nickname!r})"
        )
