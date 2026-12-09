"""Seed Postgres (or memory) catalogs from Pydantic crumb packs."""

from __future__ import annotations

from dataclasses import dataclass

from pydantic import BaseModel, ConfigDict

from timesio.content.crumbs import ContentPack, RoomCrumb
from timesio.content.definitions import (
    FloorDefinition,
    FurnitureTypeDefinition,
    IglooTypeDefinition,
    ItemDefinition,
    LocationDefinition,
    PlaceDefinition,
    PuffleTypeDefinition,
    StampCategoryDefinition,
    StampDefinition,
)
from timesio.content.repository import CatalogRepository


class SeedReport(BaseModel):
    """Counts of rows upserted per catalog table."""

    model_config = ConfigDict(frozen=True)

    places: int = 0
    items: int = 0
    floors: int = 0
    furniture: int = 0
    igloo_types: int = 0
    locations: int = 0
    puffle_types: int = 0
    stamp_categories: int = 0
    stamps: int = 0

    @property
    def total(self) -> int:
        return (
            self.places
            + self.items
            + self.floors
            + self.furniture
            + self.igloo_types
            + self.locations
            + self.puffle_types
            + self.stamp_categories
            + self.stamps
        )


@dataclass
class CatalogSeedService:
    """OOP seed path: crumbs / ContentPack → catalog repository upserts."""

    repository: CatalogRepository

    async def seed_pack(self, pack: ContentPack) -> SeedReport:
        """Upsert all catalog slices. Items before places (required_item FK)."""
        items = await self.repository.upsert_items(
            [
                ItemDefinition(
                    id=item.id,
                    name=item.name,
                    kind=item.kind,
                    cost=item.cost,
                    member_only=item.member_only,
                    is_epf=item.is_epf,
                    is_active=item.is_active,
                )
                for item in pack.items
            ]
        )
        places = await self.repository.upsert_places(
            [self.place_from_room_crumb(room) for room in pack.rooms]
        )
        floors = await self.repository.upsert_floors(
            [
                FloorDefinition(
                    id=floor.id,
                    name=floor.name,
                    cost=floor.cost,
                    member_only=floor.member_only,
                    is_active=floor.is_active,
                )
                for floor in pack.floors
            ]
        )
        furniture = await self.repository.upsert_furniture(
            [
                FurnitureTypeDefinition(
                    id=row.id,
                    name=row.name,
                    cost=row.cost,
                    member_only=row.member_only,
                    max_quantity=row.max_quantity,
                    is_active=row.is_active,
                )
                for row in pack.furniture
            ]
        )
        igloo_types = await self.repository.upsert_igloo_types(
            [
                IglooTypeDefinition(
                    id=row.id,
                    name=row.name,
                    cost=row.cost,
                    member_only=row.member_only,
                    is_active=row.is_active,
                )
                for row in pack.igloo_types
            ]
        )
        locations = await self.repository.upsert_locations(
            [
                LocationDefinition(
                    id=row.id,
                    name=row.name,
                    cost=row.cost,
                    member_only=row.member_only,
                    is_active=row.is_active,
                )
                for row in pack.locations
            ]
        )
        puffle_types = await self.repository.upsert_puffle_types(
            [
                PuffleTypeDefinition(
                    id=row.id,
                    name=row.name,
                    cost=row.cost,
                    member_only=row.member_only,
                    max_health=row.max_health,
                    is_active=row.is_active,
                )
                for row in pack.puffle_types
            ]
        )
        stamp_categories = await self.repository.upsert_stamp_categories(
            [
                StampCategoryDefinition(
                    id=row.id,
                    name=row.name,
                    sort_order=row.sort_order,
                )
                for row in pack.stamp_categories
            ]
        )
        stamps = await self.repository.upsert_stamps(
            [
                StampDefinition(
                    id=row.id,
                    category_id=row.category_id,
                    name=row.name,
                    description=row.description,
                    difficulty=row.difficulty,
                    is_active=row.is_active,
                )
                for row in pack.stamps
            ]
        )
        return SeedReport(
            places=places,
            items=items,
            floors=floors,
            furniture=furniture,
            igloo_types=igloo_types,
            locations=locations,
            puffle_types=puffle_types,
            stamp_categories=stamp_categories,
            stamps=stamps,
        )

    @staticmethod
    def place_from_room_crumb(room: RoomCrumb) -> PlaceDefinition:
        """Map a room crumb to durable place fields (drops live ``internal_id``)."""
        return PlaceDefinition(
            ext_id=room.ext_id,
            name=room.name,
            kind=room.kind,
            max_users=room.max_users,
            member_only=room.member_only,
            required_item=room.required_item,
            is_active=True,
        )
