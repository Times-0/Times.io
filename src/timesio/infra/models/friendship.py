"""Minimal durable friend graph (presence online flags stay in Redis)."""

from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    DateTime,
    ForeignKey,
    String,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from timesio.enums import FriendshipStatus
from timesio.infra.base import Base

if TYPE_CHECKING:
    from timesio.infra.models.penguin import Penguin


class Friendship(Base):
    """Directed friend edge with status (pending / accepted / blocked)."""

    __tablename__ = "friendships"
    __table_args__ = (
        UniqueConstraint("penguin_id", "friend_id", name="uq_friendships_pair"),
        CheckConstraint("penguin_id <> friend_id", name="ck_friendships_not_self"),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    penguin_id: Mapped[int] = mapped_column(
        ForeignKey("penguins.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    friend_id: Mapped[int] = mapped_column(
        ForeignKey("penguins.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    status_code: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        default=FriendshipStatus.PENDING.value,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )

    penguin: Mapped[Penguin] = relationship(
        back_populates="friendships",
        foreign_keys=[penguin_id],
    )
    friend: Mapped[Penguin] = relationship(foreign_keys=[friend_id])

    @property
    def status(self) -> FriendshipStatus:
        return FriendshipStatus(self.status_code)

    def __repr__(self) -> str:
        return (
            f"Friendship(id={self.id!r}, penguin_id={self.penguin_id!r}, "
            f"friend_id={self.friend_id!r}, status_code={self.status_code!r})"
        )
