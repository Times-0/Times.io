"""Owned floors / igloo types / locations for AS3 ``g#gii`` non-furniture slices."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from typing import Protocol, runtime_checkable

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert as pg_insert

from timesio.errors import DomainError, WireError
from timesio.infra.models.floor import OwnedFloor
from timesio.infra.models.igloo import OwnedIglooType
from timesio.infra.models.location import OwnedLocation
from timesio.infra.postgres import PostgresPort

DEFAULT_LOCATION_ID = 1


class IglooInventoryError(DomainError):
    """Igloo asset buy failure with a wire mapping."""

    def __init__(self, message: str, *, wire: WireError) -> None:
        self.wire = wire
        super().__init__(message)


@runtime_checkable
class IglooAssetCatalogRow(Protocol):
    """Minimal catalog shape for floor / igloo-type / location crumbs."""

    id: int
    cost: int
    is_active: bool


@dataclass(frozen=True, slots=True)
class IglooAssetCatalogEntry:
    """Local catalog snapshot used by :class:`IglooInventoryService`."""

    id: int
    cost: int = 0
    is_active: bool = True
    name: str = ""


@dataclass(frozen=True, slots=True)
class BuyIglooAssetResult:
    """Result of buying one set-ownership igloo asset."""

    asset_id: int
    cost: int


class IglooInventoryStore(Protocol):
    """Persistence port for owned floors / igloo types / locations."""

    async def list_floors(self, penguin_id: int) -> list[int]: ...

    async def owns_floor(self, penguin_id: int, floor_id: int) -> bool: ...

    async def add_floor(self, penguin_id: int, floor_id: int) -> None: ...

    async def list_igloo_types(self, penguin_id: int) -> list[int]: ...

    async def owns_igloo_type(self, penguin_id: int, igloo_type_id: int) -> bool: ...

    async def add_igloo_type(self, penguin_id: int, igloo_type_id: int) -> None: ...

    async def list_locations(self, penguin_id: int) -> list[int]: ...

    async def owns_location(self, penguin_id: int, location_id: int) -> bool: ...

    async def add_location(self, penguin_id: int, location_id: int) -> None: ...


@dataclass
class MemoryIglooInventoryStore:
    """Process-local igloo asset ownership for unit tests."""

    floors: dict[int, set[int]] = field(default_factory=dict)
    igloo_types: dict[int, set[int]] = field(default_factory=dict)
    locations: dict[int, set[int]] = field(default_factory=dict)

    async def list_floors(self, penguin_id: int) -> list[int]:
        return sorted(self.floors.get(penguin_id, ()))

    async def owns_floor(self, penguin_id: int, floor_id: int) -> bool:
        return floor_id in self.floors.get(penguin_id, ())

    async def add_floor(self, penguin_id: int, floor_id: int) -> None:
        self.floors.setdefault(penguin_id, set()).add(floor_id)

    async def list_igloo_types(self, penguin_id: int) -> list[int]:
        return sorted(self.igloo_types.get(penguin_id, ()))

    async def owns_igloo_type(self, penguin_id: int, igloo_type_id: int) -> bool:
        return igloo_type_id in self.igloo_types.get(penguin_id, ())

    async def add_igloo_type(self, penguin_id: int, igloo_type_id: int) -> None:
        self.igloo_types.setdefault(penguin_id, set()).add(igloo_type_id)

    async def list_locations(self, penguin_id: int) -> list[int]:
        return sorted(self.locations.get(penguin_id, ()))

    async def owns_location(self, penguin_id: int, location_id: int) -> bool:
        return location_id in self.locations.get(penguin_id, ())

    async def add_location(self, penguin_id: int, location_id: int) -> None:
        self.locations.setdefault(penguin_id, set()).add(location_id)


@dataclass
class PostgresIglooInventoryStore:
    """Postgres-backed owned floors / igloo types / locations (SoR)."""

    postgres: PostgresPort

    async def list_floors(self, penguin_id: int) -> list[int]:
        stmt = (
            select(OwnedFloor.floor_id)
            .where(OwnedFloor.penguin_id == penguin_id)
            .order_by(OwnedFloor.floor_id.asc())
        )
        async with self.postgres.session() as session:
            return [int(row) for row in (await session.scalars(stmt)).all()]

    async def owns_floor(self, penguin_id: int, floor_id: int) -> bool:
        async with self.postgres.session() as session:
            return await session.get(OwnedFloor, (penguin_id, floor_id)) is not None

    async def add_floor(self, penguin_id: int, floor_id: int) -> None:
        async with self.postgres.session() as session, session.begin():
            stmt = (
                pg_insert(OwnedFloor)
                .values(penguin_id=penguin_id, floor_id=floor_id)
                .on_conflict_do_nothing(index_elements=["penguin_id", "floor_id"])
            )
            await session.execute(stmt)

    async def list_igloo_types(self, penguin_id: int) -> list[int]:
        stmt = (
            select(OwnedIglooType.igloo_type_id)
            .where(OwnedIglooType.penguin_id == penguin_id)
            .order_by(OwnedIglooType.igloo_type_id.asc())
        )
        async with self.postgres.session() as session:
            return [int(row) for row in (await session.scalars(stmt)).all()]

    async def owns_igloo_type(self, penguin_id: int, igloo_type_id: int) -> bool:
        async with self.postgres.session() as session:
            return await session.get(OwnedIglooType, (penguin_id, igloo_type_id)) is not None

    async def add_igloo_type(self, penguin_id: int, igloo_type_id: int) -> None:
        async with self.postgres.session() as session, session.begin():
            stmt = (
                pg_insert(OwnedIglooType)
                .values(penguin_id=penguin_id, igloo_type_id=igloo_type_id)
                .on_conflict_do_nothing(index_elements=["penguin_id", "igloo_type_id"])
            )
            await session.execute(stmt)

    async def list_locations(self, penguin_id: int) -> list[int]:
        stmt = (
            select(OwnedLocation.location_id)
            .where(OwnedLocation.penguin_id == penguin_id)
            .order_by(OwnedLocation.location_id.asc())
        )
        async with self.postgres.session() as session:
            return [int(row) for row in (await session.scalars(stmt)).all()]

    async def owns_location(self, penguin_id: int, location_id: int) -> bool:
        async with self.postgres.session() as session:
            return await session.get(OwnedLocation, (penguin_id, location_id)) is not None

    async def add_location(self, penguin_id: int, location_id: int) -> None:
        async with self.postgres.session() as session, session.begin():
            stmt = (
                pg_insert(OwnedLocation)
                .values(penguin_id=penguin_id, location_id=location_id)
                .on_conflict_do_nothing(index_elements=["penguin_id", "location_id"])
            )
            await session.execute(stmt)


def _as_catalog_entry(row: IglooAssetCatalogRow) -> IglooAssetCatalogEntry:
    name = getattr(row, "name", "")
    return IglooAssetCatalogEntry(
        id=int(row.id),
        cost=int(row.cost),
        is_active=bool(row.is_active),
        name=str(name) if name is not None else "",
    )


def _catalog_map(
    rows: Mapping[int, IglooAssetCatalogRow] | Sequence[IglooAssetCatalogRow],
) -> dict[int, IglooAssetCatalogEntry]:
    items: Sequence[IglooAssetCatalogRow] = (
        tuple(rows.values()) if isinstance(rows, Mapping) else rows
    )
    return {
        entry.id: entry for entry in (_as_catalog_entry(row) for row in items) if entry.is_active
    }


@dataclass
class IglooInventoryService:
    """Domain façade: catalog-backed buy + owned floors / igloos / locations."""

    store: IglooInventoryStore = field(default_factory=MemoryIglooInventoryStore)
    floors: dict[int, IglooAssetCatalogEntry] = field(default_factory=dict)
    igloo_types: dict[int, IglooAssetCatalogEntry] = field(default_factory=dict)
    locations: dict[int, IglooAssetCatalogEntry] = field(default_factory=dict)

    def bind_floors(
        self,
        floors: Mapping[int, IglooAssetCatalogRow] | Sequence[IglooAssetCatalogRow],
    ) -> None:
        self.floors = _catalog_map(floors)

    def bind_igloo_types(
        self,
        igloo_types: Mapping[int, IglooAssetCatalogRow] | Sequence[IglooAssetCatalogRow],
    ) -> None:
        self.igloo_types = _catalog_map(igloo_types)

    def bind_locations(
        self,
        locations: Mapping[int, IglooAssetCatalogRow] | Sequence[IglooAssetCatalogRow],
    ) -> None:
        self.locations = _catalog_map(locations)

    def floor_type(self, floor_id: int) -> IglooAssetCatalogEntry | None:
        return self.floors.get(floor_id)

    def igloo_type(self, igloo_type_id: int) -> IglooAssetCatalogEntry | None:
        return self.igloo_types.get(igloo_type_id)

    def location_type(self, location_id: int) -> IglooAssetCatalogEntry | None:
        return self.locations.get(location_id)

    async def list_floors(self, penguin_id: int) -> list[int]:
        return await self.store.list_floors(penguin_id)

    async def list_igloo_types(self, penguin_id: int) -> list[int]:
        return await self.store.list_igloo_types(penguin_id)

    async def list_locations(self, penguin_id: int) -> list[int]:
        return await self.store.list_locations(penguin_id)

    async def buy_floor(self, penguin_id: int, floor_id: int) -> BuyIglooAssetResult:
        crumb = self.floors.get(floor_id)
        if crumb is None or not crumb.is_active:
            raise IglooInventoryError(
                f"unknown floor {floor_id}",
                wire=WireError.ITEM_NOT_FOUND,
            )
        if await self.store.owns_floor(penguin_id, floor_id):
            raise IglooInventoryError(
                f"floor {floor_id} already owned",
                wire=WireError.ALREADY_OWNED,
            )
        await self.store.add_floor(penguin_id, floor_id)
        return BuyIglooAssetResult(asset_id=floor_id, cost=crumb.cost)

    async def buy_igloo_type(self, penguin_id: int, igloo_type_id: int) -> BuyIglooAssetResult:
        crumb = self.igloo_types.get(igloo_type_id)
        if crumb is None or not crumb.is_active:
            raise IglooInventoryError(
                f"unknown igloo type {igloo_type_id}",
                wire=WireError.ITEM_NOT_FOUND,
            )
        if await self.store.owns_igloo_type(penguin_id, igloo_type_id):
            raise IglooInventoryError(
                f"igloo type {igloo_type_id} already owned",
                wire=WireError.ALREADY_OWNED,
            )
        await self.store.add_igloo_type(penguin_id, igloo_type_id)
        return BuyIglooAssetResult(asset_id=igloo_type_id, cost=crumb.cost)

    async def buy_location(self, penguin_id: int, location_id: int) -> BuyIglooAssetResult:
        crumb = self.locations.get(location_id)
        if crumb is None or not crumb.is_active:
            raise IglooInventoryError(
                f"unknown location {location_id}",
                wire=WireError.ITEM_NOT_FOUND,
            )
        if await self.store.owns_location(penguin_id, location_id):
            raise IglooInventoryError(
                f"location {location_id} already owned",
                wire=WireError.ALREADY_OWNED,
            )
        await self.store.add_location(penguin_id, location_id)
        return BuyIglooAssetResult(asset_id=location_id, cost=crumb.cost)


__all__ = [
    "DEFAULT_LOCATION_ID",
    "BuyIglooAssetResult",
    "IglooAssetCatalogEntry",
    "IglooAssetCatalogRow",
    "IglooInventoryError",
    "IglooInventoryService",
    "IglooInventoryStore",
    "MemoryIglooInventoryStore",
    "PostgresIglooInventoryStore",
]
