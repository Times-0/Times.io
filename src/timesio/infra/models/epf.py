"""EPF agent state and COM message catalog tables."""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Integer,
    SmallInteger,
    Text,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from timesio.infra.base import Base


class EpfAgent(Base):
    """1:1 EPF / PSA agent progress for a penguin (spy-phone surface)."""

    __tablename__ = "epf_agents"
    __table_args__ = (
        CheckConstraint(
            "field_op_status >= 0 AND field_op_status <= 2",
            name="ck_epf_agents_field_op_status",
        ),
        CheckConstraint("career_medals >= 0", name="ck_epf_agents_career_medals"),
        CheckConstraint("agent_medals >= 0", name="ck_epf_agents_agent_medals"),
    )

    penguin_id: Mapped[int] = mapped_column(
        ForeignKey("penguins.id", ondelete="CASCADE"),
        primary_key=True,
    )
    is_agent: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    field_op_status: Mapped[int] = mapped_column(SmallInteger, nullable=False, default=0)
    career_medals: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    agent_medals: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    last_field_op: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )
    com_message_read_at: Mapped[datetime] = mapped_column(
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

    def __repr__(self) -> str:
        return (
            f"EpfAgent(penguin_id={self.penguin_id!r}, is_agent={self.is_agent!r}, "
            f"field_op_status={self.field_op_status!r})"
        )


class EpfComMessage(Base):
    """Broadcast EPF COM / spy-phone message (newest first on wire)."""

    __tablename__ = "epf_com_messages"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    body: Mapped[str] = mapped_column(Text, nullable=False)
    character_id: Mapped[int] = mapped_column(Integer, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )

    def __repr__(self) -> str:
        return f"EpfComMessage(id={self.id!r}, character_id={self.character_id!r})"
