"""Content-pack crumbs validated with Pydantic at the file/API boundary.

Crumbs seed/import into Postgres catalog tables (secondary SoR). Domain engines
consume hydrated definitions (or these DTOs) rather than raw dicts.
Occupancy never lives in crumbs or Postgres — see ``docs/schema-architecture.md``.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Self

from pydantic import BaseModel, ConfigDict, Field, model_validator

from timesio.domain.room import RoomDefinition
from timesio.enums import ItemKind, RoomKind, StampDifficulty


class RoomCrumb(BaseModel):
    """One room entry from a crumbs JSON pack.

    ``internal_id`` is a live-instance hint for hydrate (not stored on ``places``).
    Catalog SoR key is ``ext_id``.
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    internal_id: int
    ext_id: int
    name: str
    kind: RoomKind = RoomKind.PLACE
    max_users: int = Field(default=80, ge=1)
    member_only: bool = False
    required_item: int | None = None

    def to_definition(self) -> RoomDefinition:
        return RoomDefinition.model_validate(self.model_dump())


class RoomCatalog(BaseModel):
    """Top-level rooms crumb document."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    rooms: tuple[RoomCrumb, ...] = ()

    def definitions(self) -> list[RoomDefinition]:
        return [room.to_definition() for room in self.rooms]

    def internal_id_map(self) -> dict[int, int]:
        """Preferred ``ext_id → internal_id`` for a single live instance each."""
        return {room.ext_id: room.internal_id for room in self.rooms}


class ItemCrumb(BaseModel):
    """Clothing / award item crumb."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    id: int
    name: str
    kind: ItemKind = ItemKind.OTHER
    cost: int = Field(default=0, ge=0)
    member_only: bool = False
    is_epf: bool = False
    is_active: bool = True


class ItemCatalog(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    items: tuple[ItemCrumb, ...] = ()


class FloorCrumb(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    id: int
    name: str
    cost: int = Field(default=0, ge=0)
    member_only: bool = False
    is_active: bool = True


class FloorCatalog(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    floors: tuple[FloorCrumb, ...] = ()


class FurnitureTypeCrumb(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    id: int
    name: str
    cost: int = Field(default=0, ge=0)
    member_only: bool = False
    max_quantity: int | None = Field(default=None, ge=1)
    is_active: bool = True


class FurnitureCatalog(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    furniture: tuple[FurnitureTypeCrumb, ...] = ()


class IglooTypeCrumb(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    id: int
    name: str
    cost: int = Field(default=0, ge=0)
    member_only: bool = False
    is_active: bool = True


class IglooTypeCatalog(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    igloo_types: tuple[IglooTypeCrumb, ...] = ()


class LocationCrumb(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    id: int
    name: str
    cost: int = Field(default=0, ge=0)
    member_only: bool = False
    is_active: bool = True


class LocationCatalog(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    locations: tuple[LocationCrumb, ...] = ()


class PuffleTypeCrumb(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    id: int
    name: str
    cost: int = Field(default=0, ge=0)
    member_only: bool = False
    max_health: int = Field(default=100, ge=1)
    is_active: bool = True


class PuffleTypeCatalog(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    puffle_types: tuple[PuffleTypeCrumb, ...] = ()


class StampCategoryCrumb(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    id: int
    name: str
    sort_order: int = 0


class StampCrumb(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    id: int
    category_id: int
    name: str
    description: str | None = None
    difficulty: StampDifficulty = StampDifficulty.EASY
    is_active: bool = True


class StampCatalog(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    categories: tuple[StampCategoryCrumb, ...] = ()
    stamps: tuple[StampCrumb, ...] = ()

    @model_validator(mode="after")
    def _categories_exist(self) -> Self:
        known = {c.id for c in self.categories}
        missing = sorted({s.category_id for s in self.stamps if s.category_id not in known})
        if missing:
            raise ValueError(f"stamp category_id(s) missing from categories: {missing}")
        return self


class ContentPack(BaseModel):
    """Aggregate crumb pack used for seed/import into Postgres catalogs."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    rooms: tuple[RoomCrumb, ...] = ()
    items: tuple[ItemCrumb, ...] = ()
    floors: tuple[FloorCrumb, ...] = ()
    furniture: tuple[FurnitureTypeCrumb, ...] = ()
    igloo_types: tuple[IglooTypeCrumb, ...] = ()
    locations: tuple[LocationCrumb, ...] = ()
    puffle_types: tuple[PuffleTypeCrumb, ...] = ()
    stamp_categories: tuple[StampCategoryCrumb, ...] = ()
    stamps: tuple[StampCrumb, ...] = ()

    @model_validator(mode="after")
    def _stamp_categories_exist(self) -> Self:
        known = {c.id for c in self.stamp_categories}
        missing = sorted({s.category_id for s in self.stamps if s.category_id not in known})
        if missing:
            raise ValueError(f"stamp category_id(s) missing from categories: {missing}")
        return self

    @classmethod
    def from_mapping(cls, data: dict[str, Any]) -> Self:
        return cls.model_validate(data)

    @classmethod
    def from_json(cls, raw: str | bytes) -> Self:
        payload = json.loads(raw)
        if not isinstance(payload, dict):
            raise TypeError("content pack JSON root must be an object")
        return cls.from_mapping(payload)

    @classmethod
    def from_path(cls, path: str | Path) -> Self:
        return cls.from_json(Path(path).read_text(encoding="utf-8"))

    def room_catalog(self) -> RoomCatalog:
        return RoomCatalog(rooms=self.rooms)

    def stamp_catalog(self) -> StampCatalog:
        return StampCatalog(categories=self.stamp_categories, stamps=self.stamps)
