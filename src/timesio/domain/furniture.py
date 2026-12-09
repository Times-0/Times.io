"""Furniture inventory + igloo placement domain (list / buy / layout mutate)."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field, replace
from typing import Protocol, runtime_checkable

from sqlalchemy import delete, select
from sqlalchemy.dialects.postgresql import insert as pg_insert

from timesio.domain.igloo_inventory import DEFAULT_LOCATION_ID
from timesio.errors import DomainError, WireError
from timesio.infra.models.furniture import OwnedFurniture
from timesio.infra.models.igloo import IglooHome, IglooPlacement
from timesio.infra.postgres import PostgresPort

MAX_PLACEMENTS = 100
DEFAULT_IGLOO_TYPE_ID = 1


class FurnitureError(DomainError):
    """Furniture buy / layout failure with a wire mapping."""

    def __init__(self, message: str, *, wire: WireError) -> None:
        self.wire = wire
        super().__init__(message)


@runtime_checkable
class FurnitureCatalogRow(Protocol):
    """Minimal catalog shape (avoids importing content DTOs into domain)."""

    id: int
    cost: int
    max_quantity: int | None
    is_active: bool


@dataclass(frozen=True, slots=True)
class FurnitureCatalogEntry:
    """Local catalog snapshot used by :class:`FurnitureService`."""

    id: int
    cost: int = 0
    max_quantity: int | None = None
    is_active: bool = True
    name: str = ""


@dataclass(frozen=True, slots=True)
class OwnedFurnitureQty:
    """Owned furniture type with quantity."""

    furniture_type_id: int
    quantity: int


@dataclass(frozen=True, slots=True)
class FurniturePlacement:
    """One placed furniture instance inside an igloo layout."""

    furniture_type_id: int
    x: int = 0
    y: int = 0
    rotation: int = 0
    frame: int = 0


@dataclass(frozen=True, slots=True)
class IglooHomeState:
    """Active igloo decoration snapshot for ``g#gm`` / layout ops."""

    penguin_id: int
    igloo_type_id: int = DEFAULT_IGLOO_TYPE_ID
    floor_id: int = 0
    location_id: int = DEFAULT_LOCATION_ID
    music_id: int = 0
    locked: bool = False
    placements: tuple[FurniturePlacement, ...] = ()


@dataclass(frozen=True, slots=True)
class BuyFurnitureResult:
    """Result of buying one furniture unit from the catalog."""

    owned: OwnedFurnitureQty
    cost: int


class FurnitureStore(Protocol):
    """Persistence port for furniture inventory + placements + home shell."""

    async def list_owned(self, penguin_id: int) -> list[OwnedFurnitureQty]: ...

    async def get_quantity(self, penguin_id: int, furniture_type_id: int) -> int: ...

    async def add_owned(
        self,
        penguin_id: int,
        furniture_type_id: int,
        *,
        quantity: int = 1,
    ) -> OwnedFurnitureQty: ...

    async def get_home(self, penguin_id: int) -> IglooHomeState: ...

    async def ensure_home(
        self,
        penguin_id: int,
        *,
        igloo_type_id: int = DEFAULT_IGLOO_TYPE_ID,
    ) -> IglooHomeState: ...

    async def replace_placements(
        self,
        penguin_id: int,
        placements: Sequence[FurniturePlacement],
    ) -> IglooHomeState: ...


@dataclass
class MemoryFurnitureStore:
    """Process-local furniture store for unit tests and early scaffolding."""

    owned: dict[int, dict[int, int]] = field(default_factory=dict)
    homes: dict[int, IglooHomeState] = field(default_factory=dict)

    async def list_owned(self, penguin_id: int) -> list[OwnedFurnitureQty]:
        bucket = self.owned.get(penguin_id, {})
        return [
            OwnedFurnitureQty(furniture_type_id=fid, quantity=qty)
            for fid, qty in sorted(bucket.items())
            if qty > 0
        ]

    async def get_quantity(self, penguin_id: int, furniture_type_id: int) -> int:
        return self.owned.get(penguin_id, {}).get(furniture_type_id, 0)

    async def add_owned(
        self,
        penguin_id: int,
        furniture_type_id: int,
        *,
        quantity: int = 1,
    ) -> OwnedFurnitureQty:
        bucket = self.owned.setdefault(penguin_id, {})
        next_qty = bucket.get(furniture_type_id, 0) + quantity
        bucket[furniture_type_id] = next_qty
        return OwnedFurnitureQty(furniture_type_id=furniture_type_id, quantity=next_qty)

    async def get_home(self, penguin_id: int) -> IglooHomeState:
        home = self.homes.get(penguin_id)
        if home is None:
            return IglooHomeState(penguin_id=penguin_id)
        return home

    async def ensure_home(
        self,
        penguin_id: int,
        *,
        igloo_type_id: int = DEFAULT_IGLOO_TYPE_ID,
    ) -> IglooHomeState:
        home = self.homes.get(penguin_id)
        if home is None:
            home = IglooHomeState(penguin_id=penguin_id, igloo_type_id=igloo_type_id)
            self.homes[penguin_id] = home
        return home

    async def replace_placements(
        self,
        penguin_id: int,
        placements: Sequence[FurniturePlacement],
    ) -> IglooHomeState:
        home = await self.ensure_home(penguin_id)
        updated = replace(home, placements=tuple(placements))
        self.homes[penguin_id] = updated
        return updated


@dataclass
class PostgresFurnitureStore:
    """Postgres-backed owned furniture + igloo placements (SoR)."""

    postgres: PostgresPort

    async def list_owned(self, penguin_id: int) -> list[OwnedFurnitureQty]:
        stmt = (
            select(OwnedFurniture)
            .where(OwnedFurniture.penguin_id == penguin_id)
            .order_by(OwnedFurniture.furniture_type_id.asc())
        )
        async with self.postgres.session() as session:
            rows = (await session.scalars(stmt)).all()
        return [
            OwnedFurnitureQty(
                furniture_type_id=int(row.furniture_type_id),
                quantity=int(row.quantity),
            )
            for row in rows
            if int(row.quantity) > 0
        ]

    async def get_quantity(self, penguin_id: int, furniture_type_id: int) -> int:
        async with self.postgres.session() as session:
            row = await session.get(OwnedFurniture, (penguin_id, furniture_type_id))
        return 0 if row is None else int(row.quantity)

    async def add_owned(
        self,
        penguin_id: int,
        furniture_type_id: int,
        *,
        quantity: int = 1,
    ) -> OwnedFurnitureQty:
        async with self.postgres.session() as session, session.begin():
            stmt = (
                pg_insert(OwnedFurniture)
                .values(
                    penguin_id=penguin_id,
                    furniture_type_id=furniture_type_id,
                    quantity=quantity,
                )
                .on_conflict_do_update(
                    index_elements=["penguin_id", "furniture_type_id"],
                    set_={"quantity": OwnedFurniture.quantity + quantity},
                )
                .returning(OwnedFurniture.quantity)
            )
            next_qty = int(await session.scalar(stmt) or quantity)
            return OwnedFurnitureQty(
                furniture_type_id=furniture_type_id,
                quantity=next_qty,
            )

    async def get_home(self, penguin_id: int) -> IglooHomeState:
        async with self.postgres.session() as session:
            home = await session.get(IglooHome, penguin_id)
            if home is None:
                return IglooHomeState(penguin_id=penguin_id)
            placements = (
                await session.scalars(
                    select(IglooPlacement)
                    .where(IglooPlacement.penguin_id == penguin_id)
                    .order_by(IglooPlacement.id.asc())
                )
            ).all()
        return IglooHomeState(
            penguin_id=penguin_id,
            igloo_type_id=int(home.igloo_type_id),
            floor_id=0 if home.floor_id is None else int(home.floor_id),
            location_id=(
                DEFAULT_LOCATION_ID if home.location_id is None else int(home.location_id)
            ),
            music_id=0 if home.music_id is None else int(home.music_id),
            locked=False,
            placements=tuple(
                FurniturePlacement(
                    furniture_type_id=int(row.furniture_type_id),
                    x=int(row.x),
                    y=int(row.y),
                    rotation=int(row.rotation),
                    frame=int(row.frame),
                )
                for row in placements
            ),
        )

    async def ensure_home(
        self,
        penguin_id: int,
        *,
        igloo_type_id: int = DEFAULT_IGLOO_TYPE_ID,
    ) -> IglooHomeState:
        async with self.postgres.session() as session, session.begin():
            home = await session.get(IglooHome, penguin_id)
            if home is None:
                home = IglooHome(penguin_id=penguin_id, igloo_type_id=igloo_type_id)
                session.add(home)
                await session.flush()
        return await self.get_home(penguin_id)

    async def replace_placements(
        self,
        penguin_id: int,
        placements: Sequence[FurniturePlacement],
    ) -> IglooHomeState:
        await self.ensure_home(penguin_id)
        async with self.postgres.session() as session, session.begin():
            await session.execute(
                delete(IglooPlacement).where(IglooPlacement.penguin_id == penguin_id)
            )
            for placement in placements:
                session.add(
                    IglooPlacement(
                        penguin_id=penguin_id,
                        furniture_type_id=placement.furniture_type_id,
                        x=placement.x,
                        y=placement.y,
                        rotation=placement.rotation,
                        frame=placement.frame,
                    )
                )
            await session.flush()
        return await self.get_home(penguin_id)


def _as_catalog_entry(row: FurnitureCatalogRow) -> FurnitureCatalogEntry:
    name = getattr(row, "name", "")
    return FurnitureCatalogEntry(
        id=int(row.id),
        cost=int(row.cost),
        max_quantity=None if row.max_quantity is None else int(row.max_quantity),
        is_active=bool(row.is_active),
        name=str(name) if name is not None else "",
    )


@dataclass
class FurnitureService:
    """Domain façade: catalog-backed buy + owned inventory + layout mutate."""

    store: FurnitureStore = field(default_factory=MemoryFurnitureStore)
    catalog: dict[int, FurnitureCatalogEntry] = field(default_factory=dict)
    max_placements: int = MAX_PLACEMENTS

    def bind_catalog(
        self,
        furniture: Mapping[int, FurnitureCatalogRow] | Sequence[FurnitureCatalogRow],
    ) -> None:
        rows: Sequence[FurnitureCatalogRow] = (
            tuple(furniture.values()) if isinstance(furniture, Mapping) else furniture
        )
        self.catalog = {
            entry.id: entry for entry in (_as_catalog_entry(row) for row in rows) if entry.is_active
        }

    def furniture_type(self, furniture_type_id: int) -> FurnitureCatalogEntry | None:
        return self.catalog.get(furniture_type_id)

    async def list_owned(self, penguin_id: int) -> list[OwnedFurnitureQty]:
        return await self.store.list_owned(penguin_id)

    async def list_placements(self, penguin_id: int) -> list[FurniturePlacement]:
        home = await self.store.get_home(penguin_id)
        return list(home.placements)

    async def get_home(self, penguin_id: int) -> IglooHomeState:
        return await self.store.get_home(penguin_id)

    async def ensure_home(self, penguin_id: int) -> IglooHomeState:
        return await self.store.ensure_home(penguin_id)

    async def buy(
        self,
        penguin_id: int,
        furniture_type_id: int,
        *,
        quantity: int = 1,
    ) -> BuyFurnitureResult:
        """Add furniture from the content catalog (caller debits economy)."""
        if quantity < 1:
            raise FurnitureError("quantity must be >= 1", wire=WireError.ITEM_NOT_FOUND)
        crumb = self.catalog.get(furniture_type_id)
        if crumb is None or not crumb.is_active:
            raise FurnitureError(
                f"unknown furniture type {furniture_type_id}",
                wire=WireError.ITEM_NOT_FOUND,
            )
        current = await self.store.get_quantity(penguin_id, furniture_type_id)
        if crumb.max_quantity is not None and current + quantity > crumb.max_quantity:
            raise FurnitureError(
                f"max quantity exceeded for furniture {furniture_type_id}",
                wire=WireError.MAX_QUANTITY,
            )
        owned = await self.store.add_owned(
            penguin_id,
            furniture_type_id,
            quantity=quantity,
        )
        return BuyFurnitureResult(owned=owned, cost=crumb.cost * quantity)

    async def replace_layout(
        self,
        penguin_id: int,
        placements: Sequence[FurniturePlacement],
    ) -> IglooHomeState:
        """Full layout replace — wire ``g#ur`` place/move/remove path."""
        await self.ensure_home(penguin_id)
        items = list(placements)
        if len(items) > self.max_placements:
            raise FurnitureError(
                f"layout exceeds max placements ({self.max_placements})",
                wire=WireError.MAX_QUANTITY,
            )
        counts: dict[int, int] = {}
        for item in items:
            if item.furniture_type_id <= 0:
                raise FurnitureError(
                    "invalid furniture type id",
                    wire=WireError.ITEM_NOT_FOUND,
                )
            counts[item.furniture_type_id] = counts.get(item.furniture_type_id, 0) + 1
        for furniture_type_id, needed in counts.items():
            owned = await self.store.get_quantity(penguin_id, furniture_type_id)
            if needed > owned:
                raise FurnitureError(
                    f"not enough furniture {furniture_type_id}",
                    wire=WireError.ITEM_NOT_FOUND,
                )
        return await self.store.replace_placements(penguin_id, items)

    async def place(
        self,
        penguin_id: int,
        placement: FurniturePlacement,
    ) -> IglooHomeState:
        """Append one placement (domain helper; clients use full ``ur`` replace)."""
        current = await self.list_placements(penguin_id)
        return await self.replace_layout(penguin_id, [*current, placement])

    async def move(
        self,
        penguin_id: int,
        index: int,
        *,
        x: int,
        y: int,
        rotation: int | None = None,
        frame: int | None = None,
    ) -> IglooHomeState:
        """Move / reorient one placement by index."""
        current = await self.list_placements(penguin_id)
        if index < 0 or index >= len(current):
            raise FurnitureError("placement index out of range", wire=WireError.ITEM_NOT_FOUND)
        old = current[index]
        current[index] = FurniturePlacement(
            furniture_type_id=old.furniture_type_id,
            x=x,
            y=y,
            rotation=old.rotation if rotation is None else rotation,
            frame=old.frame if frame is None else frame,
        )
        return await self.replace_layout(penguin_id, current)

    async def remove(self, penguin_id: int, index: int) -> IglooHomeState:
        """Remove one placement by index."""
        current = await self.list_placements(penguin_id)
        if index < 0 or index >= len(current):
            raise FurnitureError("placement index out of range", wire=WireError.ITEM_NOT_FOUND)
        del current[index]
        return await self.replace_layout(penguin_id, current)


__all__ = [
    "DEFAULT_IGLOO_TYPE_ID",
    "MAX_PLACEMENTS",
    "BuyFurnitureResult",
    "FurnitureCatalogEntry",
    "FurnitureCatalogRow",
    "FurnitureError",
    "FurniturePlacement",
    "FurnitureService",
    "FurnitureStore",
    "IglooHomeState",
    "MemoryFurnitureStore",
    "OwnedFurnitureQty",
    "PostgresFurnitureStore",
]
