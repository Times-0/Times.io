"""Sound Studio owned tracks + likes (pattern text SoR; optional object-store mirror)."""

from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import (
    Boolean,
    DateTime,
    ForeignKey,
    Integer,
    PrimaryKeyConstraint,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from timesio.infra.base import Base

if TYPE_CHECKING:
    from timesio.infra.models.penguin import Penguin


class MusicTrack(Base):
    """One Sound Studio score owned by a penguin (pattern text in Postgres)."""

    __tablename__ = "music_tracks"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    penguin_id: Mapped[int] = mapped_column(
        ForeignKey("penguins.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    name: Mapped[str] = mapped_column(Text, nullable=False)
    pattern: Mapped[str] = mapped_column(Text, nullable=False)
    sharing: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )

    penguin: Mapped[Penguin] = relationship()
    likes: Mapped[list[MusicTrackLike]] = relationship(
        back_populates="track",
        cascade="all, delete-orphan",
    )

    def __repr__(self) -> str:
        return (
            f"MusicTrack(id={self.id!r}, penguin_id={self.penguin_id!r}, "
            f"name={self.name!r}, sharing={self.sharing!r})"
        )


class MusicTrackLike(Base):
    """One penguin → track like edge (daily cooldown enforced in domain)."""

    __tablename__ = "music_track_likes"
    __table_args__ = (
        PrimaryKeyConstraint("penguin_id", "track_id", name="pk_music_track_likes"),
        UniqueConstraint("penguin_id", "track_id", name="uq_music_track_likes"),
    )

    penguin_id: Mapped[int] = mapped_column(
        ForeignKey("penguins.id", ondelete="CASCADE"),
        nullable=False,
    )
    track_id: Mapped[int] = mapped_column(
        ForeignKey("music_tracks.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    liked_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )

    track: Mapped[MusicTrack] = relationship(back_populates="likes")

    def __repr__(self) -> str:
        return (
            f"MusicTrackLike(penguin_id={self.penguin_id!r}, "
            f"track_id={self.track_id!r})"
        )
