"""Igloo type catalog, ownership, active home config, and placements."""

from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import BigInteger, Boolean, DateTime, ForeignKey, Integer, String, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from timesio.enums import IglooPrivacy
from timesio.infra.base import Base

if TYPE_CHECKING:
    from timesio.infra.models.floor import Floor
    from timesio.infra.models.furniture import FurnitureType
    from timesio.infra.models.location import Location
    from timesio.infra.models.penguin import Penguin


class IglooType(Base):
    """Igloo shell / type catalog row."""

    __tablename__ = "igloo_types"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=False)
    name: Mapped[str] = mapped_column(String(64), nullable=False)
    cost: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    member_only: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )

    def __repr__(self) -> str:
        return f"IglooType(id={self.id!r}, name={self.name!r})"


class OwnedIglooType(Base):
    """Penguin ownership of an igloo type."""

    __tablename__ = "owned_igloo_types"

    penguin_id: Mapped[int] = mapped_column(
        ForeignKey("penguins.id", ondelete="CASCADE"),
        primary_key=True,
    )
    igloo_type_id: Mapped[int] = mapped_column(
        ForeignKey("igloo_types.id", ondelete="CASCADE"),
        primary_key=True,
    )
    acquired_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    penguin: Mapped[Penguin] = relationship()
    igloo_type: Mapped[IglooType] = relationship()

    def __repr__(self) -> str:
        return (
            f"OwnedIglooType(penguin_id={self.penguin_id!r}, "
            f"igloo_type_id={self.igloo_type_id!r})"
        )


class IglooHome(Base):
    """Active igloo home configuration for a penguin (placeholder for igloo features)."""

    __tablename__ = "igloo_homes"

    penguin_id: Mapped[int] = mapped_column(
        ForeignKey("penguins.id", ondelete="CASCADE"),
        primary_key=True,
    )
    igloo_type_id: Mapped[int] = mapped_column(
        ForeignKey("igloo_types.id", ondelete="RESTRICT"),
        nullable=False,
    )
    floor_id: Mapped[int | None] = mapped_column(
        ForeignKey("floors.id", ondelete="SET NULL"),
        nullable=True,
    )
    location_id: Mapped[int | None] = mapped_column(
        ForeignKey("locations.id", ondelete="SET NULL"),
        nullable=True,
    )
    music_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    privacy_code: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        default=IglooPrivacy.OPEN.value,
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )

    penguin: Mapped[Penguin] = relationship(back_populates="igloo_home")
    igloo_type: Mapped[IglooType] = relationship()
    floor: Mapped[Floor | None] = relationship()
    location: Mapped[Location | None] = relationship()
    placements: Mapped[list[IglooPlacement]] = relationship(
        back_populates="home",
        cascade="all, delete-orphan",
    )

    @property
    def privacy(self) -> IglooPrivacy:
        return IglooPrivacy(self.privacy_code)

    def __repr__(self) -> str:
        return (
            f"IglooHome(penguin_id={self.penguin_id!r}, "
            f"igloo_type_id={self.igloo_type_id!r}, privacy_code={self.privacy_code!r})"
        )


class IglooPlacement(Base):
    """One furniture placement inside a penguin's igloo home."""

    __tablename__ = "igloo_placements"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    penguin_id: Mapped[int] = mapped_column(
        ForeignKey("igloo_homes.penguin_id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    furniture_type_id: Mapped[int] = mapped_column(
        ForeignKey("furniture_types.id", ondelete="RESTRICT"),
        nullable=False,
    )
    x: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    y: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    rotation: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    frame: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    home: Mapped[IglooHome] = relationship(back_populates="placements")
    furniture_type: Mapped[FurnitureType] = relationship()

    def __repr__(self) -> str:
        return (
            f"IglooPlacement(id={self.id!r}, penguin_id={self.penguin_id!r}, "
            f"furniture_type_id={self.furniture_type_id!r})"
        )
