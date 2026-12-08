"""Staff moderation notes (audit text beside ban events)."""

from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import BigInteger, DateTime, ForeignKey, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from timesio.enums import ModerationNoteKind
from timesio.infra.base import Base

if TYPE_CHECKING:
    from timesio.infra.models.penguin import Penguin


class ModerationNote(Base):
    """Free-text staff note attached to a penguin."""

    __tablename__ = "moderation_notes"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    penguin_id: Mapped[int] = mapped_column(
        ForeignKey("penguins.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    author_id: Mapped[int | None] = mapped_column(
        ForeignKey("penguins.id", ondelete="SET NULL"),
        nullable=True,
    )
    kind_code: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        default=ModerationNoteKind.GENERAL.value,
    )
    body: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    penguin: Mapped[Penguin] = relationship(
        back_populates="moderation_notes",
        foreign_keys=[penguin_id],
    )
    author: Mapped[Penguin | None] = relationship(foreign_keys=[author_id])

    @property
    def kind(self) -> ModerationNoteKind:
        return ModerationNoteKind(self.kind_code)

    def __repr__(self) -> str:
        return (
            f"ModerationNote(id={self.id!r}, penguin_id={self.penguin_id!r}, "
            f"kind_code={self.kind_code!r})"
        )
