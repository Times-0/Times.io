"""Runtime catalog definition DTOs hydrated from Postgres (or memory) SoR."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field

from timesio.domain.room import RoomDefinition
from timesio.enums import ItemKind, RoomKind, StampDifficulty


class PlaceDefinition(BaseModel):
    """Durable place catalog row shape (no live ``internal_id``)."""

    model_config = ConfigDict(frozen=True)

    ext_id: int
    name: str
    kind: RoomKind = RoomKind.PLACE
    max_users: int = Field(default=80, ge=1)
    member_only: bool = False
    required_item: int | None = None
    is_active: bool = True

    def to_room_definition(self, internal_id: int) -> RoomDefinition:
        return RoomDefinition(
            internal_id=internal_id,
            ext_id=self.ext_id,
            name=self.name,
            kind=self.kind,
            max_users=self.max_users,
            member_only=self.member_only,
            required_item=self.required_item,
        )


class ItemDefinition(BaseModel):
    model_config = ConfigDict(frozen=True)

    id: int
    name: str
    kind: ItemKind = ItemKind.OTHER
    cost: int = Field(default=0, ge=0)
    member_only: bool = False
    is_epf: bool = False
    is_active: bool = True


class FloorDefinition(BaseModel):
    model_config = ConfigDict(frozen=True)

    id: int
    name: str
    cost: int = Field(default=0, ge=0)
    member_only: bool = False
    is_active: bool = True


class FurnitureTypeDefinition(BaseModel):
    model_config = ConfigDict(frozen=True)

    id: int
    name: str
    cost: int = Field(default=0, ge=0)
    member_only: bool = False
    max_quantity: int | None = Field(default=None, ge=1)
    is_active: bool = True


class IglooTypeDefinition(BaseModel):
    model_config = ConfigDict(frozen=True)

    id: int
    name: str
    cost: int = Field(default=0, ge=0)
    member_only: bool = False
    is_active: bool = True


class LocationDefinition(BaseModel):
    model_config = ConfigDict(frozen=True)

    id: int
    name: str
    cost: int = Field(default=0, ge=0)
    member_only: bool = False
    is_active: bool = True


class PuffleTypeDefinition(BaseModel):
    model_config = ConfigDict(frozen=True)

    id: int
    name: str
    cost: int = Field(default=0, ge=0)
    member_only: bool = False
    max_health: int = Field(default=100, ge=1)
    is_active: bool = True


class StampCategoryDefinition(BaseModel):
    model_config = ConfigDict(frozen=True)

    id: int
    name: str
    sort_order: int = 0


class StampDefinition(BaseModel):
    model_config = ConfigDict(frozen=True)

    id: int
    category_id: int
    name: str
    description: str | None = None
    difficulty: StampDifficulty = StampDifficulty.EASY
    is_active: bool = True


class ContentSnapshot(BaseModel):
    """Hydrated catalog snapshot ready for world/room runtime wiring."""

    model_config = ConfigDict(frozen=True)

    rooms: tuple[RoomDefinition, ...] = ()
    places: tuple[PlaceDefinition, ...] = ()
    items: tuple[ItemDefinition, ...] = ()
    floors: tuple[FloorDefinition, ...] = ()
    furniture: tuple[FurnitureTypeDefinition, ...] = ()
    igloo_types: tuple[IglooTypeDefinition, ...] = ()
    locations: tuple[LocationDefinition, ...] = ()
    puffle_types: tuple[PuffleTypeDefinition, ...] = ()
    stamp_categories: tuple[StampCategoryDefinition, ...] = ()
    stamps: tuple[StampDefinition, ...] = ()

    def item_by_id(self) -> dict[int, ItemDefinition]:
        return {item.id: item for item in self.items if item.is_active}

    def furniture_by_id(self) -> dict[int, FurnitureTypeDefinition]:
        return {row.id: row for row in self.furniture if row.is_active}

    def place_by_ext(self) -> dict[int, PlaceDefinition]:
        return {place.ext_id: place for place in self.places if place.is_active}
