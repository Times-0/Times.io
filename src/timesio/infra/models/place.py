"""Place (room) catalog mapped table — ext_id SoR; live internal_id is memory-only."""

from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import Boolean, DateTime, ForeignKey, Integer, String, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from timesio.enums import RoomKind
from timesio.infra.base import Base

if TYPE_CHECKING:
    from timesio.infra.models.item import Item


class Place(Base):
    """Durable place catalog row keyed by client ``ext_id``."""

    __tablename__ = "places"

    ext_id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=False)
    name: Mapped[str] = mapped_column(String(64), nullable=False)
    kind_code: Mapped[str] = mapped_column(String(32), nullable=False, default=RoomKind.PLACE.value)
    max_users: Mapped[int] = mapped_column(Integer, nullable=False, default=80)
    member_only: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    required_item_id: Mapped[int | None] = mapped_column(
        ForeignKey("items.id", ondelete="SET NULL"),
        nullable=True,
    )
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )

    required_item: Mapped[Item | None] = relationship()

    @property
    def kind(self) -> RoomKind:
        return RoomKind(self.kind_code)

    def __repr__(self) -> str:
        return f"Place(ext_id={self.ext_id!r}, name={self.name!r}, kind_code={self.kind_code!r})"
