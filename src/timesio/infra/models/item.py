"""Item catalog mapped table (clothing / awards)."""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import Boolean, DateTime, Integer, String, func
from sqlalchemy.orm import Mapped, mapped_column

from timesio.enums import ItemKind
from timesio.infra.base import Base


class Item(Base):
    """Durable item catalog row (client item id is PK)."""

    __tablename__ = "items"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=False)
    name: Mapped[str] = mapped_column(String(64), nullable=False)
    kind_code: Mapped[str] = mapped_column(String(32), nullable=False)
    cost: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    member_only: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    is_epf: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )

    @property
    def kind(self) -> ItemKind:
        return ItemKind(self.kind_code)

    def __repr__(self) -> str:
        return f"Item(id={self.id!r}, name={self.name!r}, kind_code={self.kind_code!r})"
