"""World registry mapped table (multi-world Redis host:port companion)."""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import DateTime, Integer, String, func
from sqlalchemy.orm import Mapped, mapped_column

from timesio.infra.base import Base


class World(Base):
    """Durable world registry row (capacity / listen address)."""

    __tablename__ = "worlds"

    id: Mapped[str] = mapped_column(String(32), primary_key=True)
    name: Mapped[str] = mapped_column(String(64), nullable=False)
    host: Mapped[str] = mapped_column(String(255), nullable=False, default="0.0.0.0")
    port: Mapped[int] = mapped_column(Integer, nullable=False, default=9875)
    capacity: Mapped[int] = mapped_column(Integer, nullable=False, default=200)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    def __repr__(self) -> str:
        return f"World(id={self.id!r}, name={self.name!r}, port={self.port!r})"
