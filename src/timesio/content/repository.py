"""Catalog SoR ports: memory test double + Postgres async repository."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Protocol, TypeVar

from sqlalchemy import ColumnElement, Select, select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.orm import InstrumentedAttribute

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
from timesio.enums import ItemKind, RoomKind, StampDifficulty
from timesio.infra.base import Base
from timesio.infra.models.floor import Floor
from timesio.infra.models.furniture import FurnitureType
from timesio.infra.models.igloo import IglooType
from timesio.infra.models.item import Item
from timesio.infra.models.location import Location
from timesio.infra.models.place import Place
from timesio.infra.models.puffle import PuffleType
from timesio.infra.models.stamp import Stamp, StampCategory
from timesio.infra.postgres import PostgresPort

_ModelT = TypeVar("_ModelT", bound=Base)
_OrderExpr = ColumnElement[Any] | InstrumentedAttribute[Any]
_OrderBy = _OrderExpr | tuple[_OrderExpr, ...]


class CatalogRepository(Protocol):
    """Durable content catalogs (places/items/floors/…)."""

    async def upsert_places(self, rows: list[PlaceDefinition]) -> int: ...

    async def upsert_items(self, rows: list[ItemDefinition]) -> int: ...

    async def upsert_floors(self, rows: list[FloorDefinition]) -> int: ...

    async def upsert_furniture(self, rows: list[FurnitureTypeDefinition]) -> int: ...

    async def upsert_igloo_types(self, rows: list[IglooTypeDefinition]) -> int: ...

    async def upsert_locations(self, rows: list[LocationDefinition]) -> int: ...

    async def upsert_puffle_types(self, rows: list[PuffleTypeDefinition]) -> int: ...

    async def upsert_stamp_categories(self, rows: list[StampCategoryDefinition]) -> int: ...

    async def upsert_stamps(self, rows: list[StampDefinition]) -> int: ...

    async def list_places(self, *, active_only: bool = True) -> list[PlaceDefinition]: ...

    async def list_items(self, *, active_only: bool = True) -> list[ItemDefinition]: ...

    async def list_floors(self, *, active_only: bool = True) -> list[FloorDefinition]: ...

    async def list_furniture(
        self, *, active_only: bool = True
    ) -> list[FurnitureTypeDefinition]: ...

    async def list_igloo_types(
        self, *, active_only: bool = True
    ) -> list[IglooTypeDefinition]: ...

    async def list_locations(
        self, *, active_only: bool = True
    ) -> list[LocationDefinition]: ...

    async def list_puffle_types(
        self, *, active_only: bool = True
    ) -> list[PuffleTypeDefinition]: ...

    async def list_stamp_categories(self) -> list[StampCategoryDefinition]: ...

    async def list_stamps(self, *, active_only: bool = True) -> list[StampDefinition]: ...


@dataclass
class MemoryCatalogRepository:
    """Process-local catalog SoR for unit tests."""

    places: dict[int, PlaceDefinition] = field(default_factory=dict)
    items: dict[int, ItemDefinition] = field(default_factory=dict)
    floors: dict[int, FloorDefinition] = field(default_factory=dict)
    furniture: dict[int, FurnitureTypeDefinition] = field(default_factory=dict)
    igloo_types: dict[int, IglooTypeDefinition] = field(default_factory=dict)
    locations: dict[int, LocationDefinition] = field(default_factory=dict)
    puffle_types: dict[int, PuffleTypeDefinition] = field(default_factory=dict)
    stamp_categories: dict[int, StampCategoryDefinition] = field(default_factory=dict)
    stamps: dict[int, StampDefinition] = field(default_factory=dict)

    async def upsert_places(self, rows: list[PlaceDefinition]) -> int:
        for row in rows:
            self.places[row.ext_id] = row
        return len(rows)

    async def upsert_items(self, rows: list[ItemDefinition]) -> int:
        for row in rows:
            self.items[row.id] = row
        return len(rows)

    async def upsert_floors(self, rows: list[FloorDefinition]) -> int:
        for row in rows:
            self.floors[row.id] = row
        return len(rows)

    async def upsert_furniture(self, rows: list[FurnitureTypeDefinition]) -> int:
        for row in rows:
            self.furniture[row.id] = row
        return len(rows)

    async def upsert_igloo_types(self, rows: list[IglooTypeDefinition]) -> int:
        for row in rows:
            self.igloo_types[row.id] = row
        return len(rows)

    async def upsert_locations(self, rows: list[LocationDefinition]) -> int:
        for row in rows:
            self.locations[row.id] = row
        return len(rows)

    async def upsert_puffle_types(self, rows: list[PuffleTypeDefinition]) -> int:
        for row in rows:
            self.puffle_types[row.id] = row
        return len(rows)

    async def upsert_stamp_categories(self, rows: list[StampCategoryDefinition]) -> int:
        for row in rows:
            self.stamp_categories[row.id] = row
        return len(rows)

    async def upsert_stamps(self, rows: list[StampDefinition]) -> int:
        for row in rows:
            self.stamps[row.id] = row
        return len(rows)

    async def list_places(self, *, active_only: bool = True) -> list[PlaceDefinition]:
        rows = list(self.places.values())
        if active_only:
            rows = [r for r in rows if r.is_active]
        return sorted(rows, key=lambda r: r.ext_id)

    async def list_items(self, *, active_only: bool = True) -> list[ItemDefinition]:
        rows = list(self.items.values())
        if active_only:
            rows = [r for r in rows if r.is_active]
        return sorted(rows, key=lambda r: r.id)

    async def list_floors(self, *, active_only: bool = True) -> list[FloorDefinition]:
        rows = list(self.floors.values())
        if active_only:
            rows = [r for r in rows if r.is_active]
        return sorted(rows, key=lambda r: r.id)

    async def list_furniture(self, *, active_only: bool = True) -> list[FurnitureTypeDefinition]:
        rows = list(self.furniture.values())
        if active_only:
            rows = [r for r in rows if r.is_active]
        return sorted(rows, key=lambda r: r.id)

    async def list_igloo_types(self, *, active_only: bool = True) -> list[IglooTypeDefinition]:
        rows = list(self.igloo_types.values())
        if active_only:
            rows = [r for r in rows if r.is_active]
        return sorted(rows, key=lambda r: r.id)

    async def list_locations(self, *, active_only: bool = True) -> list[LocationDefinition]:
        rows = list(self.locations.values())
        if active_only:
            rows = [r for r in rows if r.is_active]
        return sorted(rows, key=lambda r: r.id)

    async def list_puffle_types(self, *, active_only: bool = True) -> list[PuffleTypeDefinition]:
        rows = list(self.puffle_types.values())
        if active_only:
            rows = [r for r in rows if r.is_active]
        return sorted(rows, key=lambda r: r.id)

    async def list_stamp_categories(self) -> list[StampCategoryDefinition]:
        return sorted(self.stamp_categories.values(), key=lambda r: (r.sort_order, r.id))

    async def list_stamps(self, *, active_only: bool = True) -> list[StampDefinition]:
        rows = list(self.stamps.values())
        if active_only:
            rows = [r for r in rows if r.is_active]
        return sorted(rows, key=lambda r: r.id)


@dataclass
class PostgresCatalogRepository:
    """SQLAlchemy async upsert/list over catalog tables."""

    postgres: PostgresPort

    async def upsert_places(self, rows: list[PlaceDefinition]) -> int:
        if not rows:
            return 0
        values = [
            {
                "ext_id": row.ext_id,
                "name": row.name,
                "kind_code": row.kind.value,
                "max_users": row.max_users,
                "member_only": row.member_only,
                "required_item_id": row.required_item,
                "is_active": row.is_active,
            }
            for row in rows
        ]
        return await self._upsert(
            Place,
            values,
            index_elements=["ext_id"],
            set_columns=(
                "name",
                "kind_code",
                "max_users",
                "member_only",
                "required_item_id",
                "is_active",
            ),
        )

    async def upsert_items(self, rows: list[ItemDefinition]) -> int:
        if not rows:
            return 0
        values = [
            {
                "id": row.id,
                "name": row.name,
                "kind_code": row.kind.value,
                "cost": row.cost,
                "member_only": row.member_only,
                "is_epf": row.is_epf,
                "is_active": row.is_active,
            }
            for row in rows
        ]
        return await self._upsert(
            Item,
            values,
            index_elements=["id"],
            set_columns=(
                "name",
                "kind_code",
                "cost",
                "member_only",
                "is_epf",
                "is_active",
            ),
        )

    async def upsert_floors(self, rows: list[FloorDefinition]) -> int:
        if not rows:
            return 0
        values = [
            {
                "id": row.id,
                "name": row.name,
                "cost": row.cost,
                "member_only": row.member_only,
                "is_active": row.is_active,
            }
            for row in rows
        ]
        return await self._upsert(
            Floor,
            values,
            index_elements=["id"],
            set_columns=("name", "cost", "member_only", "is_active"),
        )

    async def upsert_furniture(self, rows: list[FurnitureTypeDefinition]) -> int:
        if not rows:
            return 0
        values = [
            {
                "id": row.id,
                "name": row.name,
                "cost": row.cost,
                "member_only": row.member_only,
                "max_quantity": row.max_quantity,
                "is_active": row.is_active,
            }
            for row in rows
        ]
        return await self._upsert(
            FurnitureType,
            values,
            index_elements=["id"],
            set_columns=("name", "cost", "member_only", "max_quantity", "is_active"),
        )

    async def upsert_igloo_types(self, rows: list[IglooTypeDefinition]) -> int:
        if not rows:
            return 0
        values = [
            {
                "id": row.id,
                "name": row.name,
                "cost": row.cost,
                "member_only": row.member_only,
                "is_active": row.is_active,
            }
            for row in rows
        ]
        return await self._upsert(
            IglooType,
            values,
            index_elements=["id"],
            set_columns=("name", "cost", "member_only", "is_active"),
        )

    async def upsert_locations(self, rows: list[LocationDefinition]) -> int:
        if not rows:
            return 0
        values = [
            {
                "id": row.id,
                "name": row.name,
                "cost": row.cost,
                "member_only": row.member_only,
                "is_active": row.is_active,
            }
            for row in rows
        ]
        return await self._upsert(
            Location,
            values,
            index_elements=["id"],
            set_columns=("name", "cost", "member_only", "is_active"),
        )

    async def upsert_puffle_types(self, rows: list[PuffleTypeDefinition]) -> int:
        if not rows:
            return 0
        values = [
            {
                "id": row.id,
                "name": row.name,
                "cost": row.cost,
                "member_only": row.member_only,
                "max_health": row.max_health,
                "is_active": row.is_active,
            }
            for row in rows
        ]
        return await self._upsert(
            PuffleType,
            values,
            index_elements=["id"],
            set_columns=("name", "cost", "member_only", "max_health", "is_active"),
        )

    async def upsert_stamp_categories(self, rows: list[StampCategoryDefinition]) -> int:
        if not rows:
            return 0
        values = [{"id": row.id, "name": row.name, "sort_order": row.sort_order} for row in rows]
        return await self._upsert(
            StampCategory,
            values,
            index_elements=["id"],
            set_columns=("name", "sort_order"),
        )

    async def upsert_stamps(self, rows: list[StampDefinition]) -> int:
        if not rows:
            return 0
        values = [
            {
                "id": row.id,
                "category_id": row.category_id,
                "name": row.name,
                "description": row.description,
                "difficulty_code": row.difficulty.value,
                "is_active": row.is_active,
            }
            for row in rows
        ]
        return await self._upsert(
            Stamp,
            values,
            index_elements=["id"],
            set_columns=(
                "category_id",
                "name",
                "description",
                "difficulty_code",
                "is_active",
            ),
        )

    async def list_places(self, *, active_only: bool = True) -> list[PlaceDefinition]:
        rows = await self._scalars(Place, order_by=Place.ext_id)
        out: list[PlaceDefinition] = []
        for row in rows:
            if active_only and not row.is_active:
                continue
            out.append(
                PlaceDefinition(
                    ext_id=row.ext_id,
                    name=row.name,
                    kind=RoomKind(row.kind_code),
                    max_users=row.max_users,
                    member_only=row.member_only,
                    required_item=row.required_item_id,
                    is_active=row.is_active,
                )
            )
        return out

    async def list_items(self, *, active_only: bool = True) -> list[ItemDefinition]:
        rows = await self._scalars(Item, order_by=Item.id)
        out: list[ItemDefinition] = []
        for row in rows:
            if active_only and not row.is_active:
                continue
            out.append(
                ItemDefinition(
                    id=row.id,
                    name=row.name,
                    kind=ItemKind(row.kind_code),
                    cost=row.cost,
                    member_only=row.member_only,
                    is_epf=bool(row.is_epf),
                    is_active=row.is_active,
                )
            )
        return out

    async def list_floors(self, *, active_only: bool = True) -> list[FloorDefinition]:
        rows = await self._scalars(Floor, order_by=Floor.id)
        out: list[FloorDefinition] = []
        for row in rows:
            if active_only and not row.is_active:
                continue
            out.append(
                FloorDefinition(
                    id=row.id,
                    name=row.name,
                    cost=row.cost,
                    member_only=row.member_only,
                    is_active=row.is_active,
                )
            )
        return out

    async def list_furniture(self, *, active_only: bool = True) -> list[FurnitureTypeDefinition]:
        rows = await self._scalars(FurnitureType, order_by=FurnitureType.id)
        out: list[FurnitureTypeDefinition] = []
        for row in rows:
            if active_only and not row.is_active:
                continue
            out.append(
                FurnitureTypeDefinition(
                    id=row.id,
                    name=row.name,
                    cost=row.cost,
                    member_only=row.member_only,
                    max_quantity=row.max_quantity,
                    is_active=row.is_active,
                )
            )
        return out

    async def list_igloo_types(self, *, active_only: bool = True) -> list[IglooTypeDefinition]:
        rows = await self._scalars(IglooType, order_by=IglooType.id)
        out: list[IglooTypeDefinition] = []
        for row in rows:
            if active_only and not row.is_active:
                continue
            out.append(
                IglooTypeDefinition(
                    id=row.id,
                    name=row.name,
                    cost=row.cost,
                    member_only=row.member_only,
                    is_active=row.is_active,
                )
            )
        return out

    async def list_locations(self, *, active_only: bool = True) -> list[LocationDefinition]:
        rows = await self._scalars(Location, order_by=Location.id)
        out: list[LocationDefinition] = []
        for row in rows:
            if active_only and not row.is_active:
                continue
            out.append(
                LocationDefinition(
                    id=row.id,
                    name=row.name,
                    cost=row.cost,
                    member_only=row.member_only,
                    is_active=row.is_active,
                )
            )
        return out

    async def list_puffle_types(self, *, active_only: bool = True) -> list[PuffleTypeDefinition]:
        rows = await self._scalars(PuffleType, order_by=PuffleType.id)
        out: list[PuffleTypeDefinition] = []
        for row in rows:
            if active_only and not row.is_active:
                continue
            out.append(
                PuffleTypeDefinition(
                    id=row.id,
                    name=row.name,
                    cost=row.cost,
                    member_only=row.member_only,
                    max_health=row.max_health,
                    is_active=row.is_active,
                )
            )
        return out

    async def list_stamp_categories(self) -> list[StampCategoryDefinition]:
        rows = await self._scalars(
            StampCategory,
            order_by=(StampCategory.sort_order, StampCategory.id),
        )
        return [
            StampCategoryDefinition(id=row.id, name=row.name, sort_order=row.sort_order)
            for row in rows
        ]

    async def list_stamps(self, *, active_only: bool = True) -> list[StampDefinition]:
        rows = await self._scalars(Stamp, order_by=Stamp.id)
        out: list[StampDefinition] = []
        for row in rows:
            if active_only and not row.is_active:
                continue
            out.append(
                StampDefinition(
                    id=row.id,
                    category_id=row.category_id,
                    name=row.name,
                    description=row.description,
                    difficulty=StampDifficulty(row.difficulty_code),
                    is_active=row.is_active,
                )
            )
        return out

    async def _upsert(
        self,
        model: type[_ModelT],
        values: list[dict[str, Any]],
        *,
        index_elements: list[str],
        set_columns: tuple[str, ...],
    ) -> int:
        async with self.postgres.session() as session:
            if session is None:
                return 0
            stmt = pg_insert(model).values(values)
            stmt = stmt.on_conflict_do_update(
                index_elements=index_elements,
                set_={col: stmt.excluded[col] for col in set_columns},
            )
            await session.execute(stmt)
            await session.commit()
            return len(values)

    async def _scalars(self, model: type[_ModelT], *, order_by: _OrderBy) -> list[_ModelT]:
        async with self.postgres.session() as session:
            if session is None:
                return []
            stmt: Select[_ModelT]
            if isinstance(order_by, tuple):
                stmt = select(model).order_by(*order_by)
            else:
                stmt = select(model).order_by(order_by)
            result = await session.execute(stmt)
            return list(result.scalars().all())
