"""Clothing inventory + outfit equip domain (list / buy / equip / unequip)."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from typing import Protocol, runtime_checkable

from sqlalchemy import delete, select
from sqlalchemy.dialects.postgresql import insert as pg_insert

from timesio.enums import ClothingSlot, ItemKind, SettingAction
from timesio.errors import DomainError, WireError
from timesio.infra.models.inventory import InventoryEntry
from timesio.infra.models.profile import PenguinProfile
from timesio.infra.postgres import PostgresPort

# SettingAction ↔ ClothingSlot ↔ ItemKind (equip family).
SETTING_SLOT: dict[SettingAction, ClothingSlot] = {
    SettingAction.UPDATE_COLOR: ClothingSlot.COLOR,
    SettingAction.UPDATE_HEAD: ClothingSlot.HEAD,
    SettingAction.UPDATE_FACE: ClothingSlot.FACE,
    SettingAction.UPDATE_NECK: ClothingSlot.NECK,
    SettingAction.UPDATE_BODY: ClothingSlot.BODY,
    SettingAction.UPDATE_HAND: ClothingSlot.HAND,
    SettingAction.UPDATE_FEET: ClothingSlot.FEET,
    SettingAction.UPDATE_FLAG: ClothingSlot.FLAG,
    SettingAction.UPDATE_PHOTO: ClothingSlot.PHOTO,
}

SLOT_ITEM_KIND: dict[ClothingSlot, ItemKind] = {
    ClothingSlot.COLOR: ItemKind.COLOR,
    ClothingSlot.HEAD: ItemKind.HEAD,
    ClothingSlot.FACE: ItemKind.FACE,
    ClothingSlot.NECK: ItemKind.NECK,
    ClothingSlot.BODY: ItemKind.BODY,
    ClothingSlot.HAND: ItemKind.HAND,
    ClothingSlot.FEET: ItemKind.FEET,
    ClothingSlot.FLAG: ItemKind.FLAG,
    ClothingSlot.PHOTO: ItemKind.PHOTO,
}

SLOT_SETTING: dict[ClothingSlot, SettingAction] = {
    slot: action for action, slot in SETTING_SLOT.items()
}


class InventoryError(DomainError):
    """Inventory buy / equip failure with a wire mapping."""

    def __init__(self, message: str, *, wire: WireError) -> None:
        self.wire = wire
        super().__init__(message)


@runtime_checkable
class ItemCatalogRow(Protocol):
    """Minimal catalog shape (avoids importing content DTOs into domain)."""

    id: int
    cost: int
    kind: ItemKind
    member_only: bool
    is_active: bool


@dataclass(frozen=True, slots=True)
class ItemCatalogEntry:
    """Local catalog snapshot used by :class:`InventoryService`."""

    id: int
    cost: int = 0
    kind: ItemKind = ItemKind.OTHER
    member_only: bool = False
    is_epf: bool = False
    is_active: bool = True
    name: str = ""


@dataclass(frozen=True, slots=True)
class OutfitState:
    """Equipped clothing slots for one penguin (profile SoR + hot overlay)."""

    penguin_id: int
    color: int = 1
    head: int = 0
    face: int = 0
    neck: int = 0
    body: int = 0
    hand: int = 0
    feet: int = 0
    flag: int = 0
    photo: int = 0

    def slot_value(self, slot: ClothingSlot) -> int:
        return int(getattr(self, slot.value))

    def with_slot(self, slot: ClothingSlot, item_id: int) -> OutfitState:
        return OutfitState(
            penguin_id=self.penguin_id,
            color=item_id if slot is ClothingSlot.COLOR else self.color,
            head=item_id if slot is ClothingSlot.HEAD else self.head,
            face=item_id if slot is ClothingSlot.FACE else self.face,
            neck=item_id if slot is ClothingSlot.NECK else self.neck,
            body=item_id if slot is ClothingSlot.BODY else self.body,
            hand=item_id if slot is ClothingSlot.HAND else self.hand,
            feet=item_id if slot is ClothingSlot.FEET else self.feet,
            flag=item_id if slot is ClothingSlot.FLAG else self.flag,
            photo=item_id if slot is ClothingSlot.PHOTO else self.photo,
        )


@dataclass(frozen=True, slots=True)
class BuyItemResult:
    """Result of buying one clothing catalog item."""

    item_id: int
    cost: int


@dataclass(frozen=True, slots=True)
class EquipResult:
    """Result of equipping or unequipping one clothing slot."""

    slot: ClothingSlot
    item_id: int
    action: SettingAction


class InventoryStore(Protocol):
    """Persistence port for owned items + outfit slots (Postgres SoR)."""

    async def list_owned(self, penguin_id: int) -> list[int]: ...

    async def owns(self, penguin_id: int, item_id: int) -> bool: ...

    async def add_owned(self, penguin_id: int, item_id: int) -> bool: ...

    async def remove_owned(self, penguin_id: int, item_id: int) -> bool: ...

    async def get_outfit(self, penguin_id: int) -> OutfitState: ...

    async def set_slot(
        self,
        penguin_id: int,
        slot: ClothingSlot,
        item_id: int,
    ) -> OutfitState: ...


@dataclass
class MemoryInventoryStore:
    """Process-local inventory + outfit for unit tests and early scaffolding."""

    owned: dict[int, set[int]] = field(default_factory=dict)
    outfits: dict[int, OutfitState] = field(default_factory=dict)

    async def list_owned(self, penguin_id: int) -> list[int]:
        return sorted(self.owned.get(penguin_id, set()))

    async def owns(self, penguin_id: int, item_id: int) -> bool:
        return item_id in self.owned.get(penguin_id, set())

    async def add_owned(self, penguin_id: int, item_id: int) -> bool:
        bucket = self.owned.setdefault(penguin_id, set())
        if item_id in bucket:
            return False
        bucket.add(item_id)
        return True

    async def remove_owned(self, penguin_id: int, item_id: int) -> bool:
        bucket = self.owned.get(penguin_id)
        if bucket is None or item_id not in bucket:
            return False
        bucket.discard(item_id)
        return True

    async def get_outfit(self, penguin_id: int) -> OutfitState:
        outfit = self.outfits.get(penguin_id)
        if outfit is None:
            return OutfitState(penguin_id=penguin_id)
        return outfit

    async def set_slot(
        self,
        penguin_id: int,
        slot: ClothingSlot,
        item_id: int,
    ) -> OutfitState:
        current = await self.get_outfit(penguin_id)
        updated = current.with_slot(slot, item_id)
        self.outfits[penguin_id] = updated
        return updated


@dataclass
class PostgresInventoryStore:
    """Postgres-backed ``inventory`` set + ``penguin_profiles`` outfit slots."""

    postgres: PostgresPort

    async def list_owned(self, penguin_id: int) -> list[int]:
        stmt = (
            select(InventoryEntry.item_id)
            .where(InventoryEntry.penguin_id == penguin_id)
            .order_by(InventoryEntry.item_id.asc())
        )
        async with self.postgres.session() as session:
            rows = (await session.scalars(stmt)).all()
        return [int(item_id) for item_id in rows]

    async def owns(self, penguin_id: int, item_id: int) -> bool:
        async with self.postgres.session() as session:
            row = await session.get(InventoryEntry, (penguin_id, item_id))
        return row is not None

    async def add_owned(self, penguin_id: int, item_id: int) -> bool:
        async with self.postgres.session() as session, session.begin():
            stmt = (
                pg_insert(InventoryEntry)
                .values(penguin_id=penguin_id, item_id=item_id)
                .on_conflict_do_nothing(
                    index_elements=["penguin_id", "item_id"],
                )
                .returning(InventoryEntry.item_id)
            )
            inserted = await session.scalar(stmt)
            return inserted is not None

    async def remove_owned(self, penguin_id: int, item_id: int) -> bool:
        async with self.postgres.session() as session, session.begin():
            result = await session.execute(
                delete(InventoryEntry).where(
                    InventoryEntry.penguin_id == penguin_id,
                    InventoryEntry.item_id == item_id,
                )
            )
            return int(getattr(result, "rowcount", 0) or 0) > 0

    @staticmethod
    def _to_outfit(row: PenguinProfile) -> OutfitState:
        return OutfitState(
            penguin_id=int(row.penguin_id),
            color=int(row.color),
            head=int(row.head),
            face=int(row.face),
            neck=int(row.neck),
            body=int(row.body),
            hand=int(row.hand),
            feet=int(row.feet),
            flag=int(row.flag),
            photo=int(row.photo),
        )

    async def get_outfit(self, penguin_id: int) -> OutfitState:
        async with self.postgres.session() as session:
            row = await session.get(PenguinProfile, penguin_id)
        if row is None:
            return OutfitState(penguin_id=penguin_id)
        return self._to_outfit(row)

    async def set_slot(
        self,
        penguin_id: int,
        slot: ClothingSlot,
        item_id: int,
    ) -> OutfitState:
        async with self.postgres.session() as session, session.begin():
            row = await session.get(PenguinProfile, penguin_id)
            if row is None:
                raise InventoryError(
                    f"profile missing for penguin {penguin_id}",
                    wire=WireError.ITEM_NOT_FOUND,
                )
            setattr(row, slot.value, item_id)
            await session.flush()
            return self._to_outfit(row)


def _as_catalog_entry(row: ItemCatalogRow) -> ItemCatalogEntry:
    name = getattr(row, "name", "")
    kind = row.kind if isinstance(row.kind, ItemKind) else ItemKind(str(row.kind))
    return ItemCatalogEntry(
        id=int(row.id),
        cost=int(row.cost),
        kind=kind,
        member_only=bool(row.member_only),
        is_epf=bool(getattr(row, "is_epf", False)),
        is_active=bool(row.is_active),
        name=str(name) if name is not None else "",
    )


@dataclass
class InventoryService:
    """Domain façade: catalog-backed buy + owned inventory + outfit equip/remove."""

    store: InventoryStore = field(default_factory=MemoryInventoryStore)
    catalog: dict[int, ItemCatalogEntry] = field(default_factory=dict)

    def bind_catalog(
        self,
        items: Mapping[int, ItemCatalogRow] | Sequence[ItemCatalogRow],
    ) -> None:
        rows: Sequence[ItemCatalogRow] = (
            tuple(items.values()) if isinstance(items, Mapping) else items
        )
        self.catalog = {
            entry.id: entry for entry in (_as_catalog_entry(row) for row in rows) if entry.is_active
        }

    def item(self, item_id: int) -> ItemCatalogEntry | None:
        return self.catalog.get(item_id)

    async def list_owned(self, penguin_id: int) -> list[int]:
        return await self.store.list_owned(penguin_id)

    async def owns(self, penguin_id: int, item_id: int) -> bool:
        return await self.store.owns(penguin_id, item_id)

    async def get_outfit(self, penguin_id: int) -> OutfitState:
        return await self.store.get_outfit(penguin_id)

    async def buy(
        self,
        penguin_id: int,
        item_id: int,
        *,
        is_member: bool = False,
    ) -> BuyItemResult:
        """Add a clothing catalog item (caller debits economy)."""
        crumb = self.catalog.get(item_id)
        if crumb is None or not crumb.is_active:
            raise InventoryError(
                f"unknown item {item_id}",
                wire=WireError.ITEM_NOT_FOUND,
            )
        if crumb.member_only and not is_member:
            raise InventoryError(
                f"item {item_id} is member-only",
                wire=WireError.MEMBER_ONLY,
            )
        if await self.store.owns(penguin_id, item_id):
            raise InventoryError(
                f"item {item_id} already owned",
                wire=WireError.ALREADY_OWNED,
            )
        added = await self.store.add_owned(penguin_id, item_id)
        if not added:
            raise InventoryError(
                f"item {item_id} already owned",
                wire=WireError.ALREADY_OWNED,
            )
        return BuyItemResult(item_id=item_id, cost=crumb.cost)

    async def equip(
        self,
        penguin_id: int,
        action: SettingAction,
        item_id: int,
    ) -> EquipResult:
        """Equip ``item_id`` into the slot for ``action``, or unequip when ``0``."""
        slot = SETTING_SLOT[action]
        if item_id == 0:
            if slot is ClothingSlot.COLOR:
                raise InventoryError(
                    "color cannot be unequipped",
                    wire=WireError.ITEM_NOT_FOUND,
                )
            await self.store.set_slot(penguin_id, slot, 0)
            return EquipResult(slot=slot, item_id=0, action=action)

        crumb = self.catalog.get(item_id)
        if crumb is None or not crumb.is_active:
            raise InventoryError(
                f"unknown item {item_id}",
                wire=WireError.ITEM_NOT_FOUND,
            )
        expected = SLOT_ITEM_KIND[slot]
        if crumb.kind is not expected:
            raise InventoryError(
                f"item {item_id} kind {crumb.kind.value} does not fit {slot.value}",
                wire=WireError.ITEM_NOT_FOUND,
            )
        if not await self.store.owns(penguin_id, item_id):
            raise InventoryError(
                f"item {item_id} not in inventory",
                wire=WireError.ITEM_NOT_FOUND,
            )
        await self.store.set_slot(penguin_id, slot, item_id)
        return EquipResult(slot=slot, item_id=item_id, action=action)

    async def unequip(self, penguin_id: int, action: SettingAction) -> EquipResult:
        """Remove clothing from a slot (same as ``equip(..., 0)``)."""
        return await self.equip(penguin_id, action, 0)


__all__ = [
    "SETTING_SLOT",
    "SLOT_ITEM_KIND",
    "SLOT_SETTING",
    "BuyItemResult",
    "EquipResult",
    "InventoryError",
    "InventoryService",
    "InventoryStore",
    "ItemCatalogEntry",
    "ItemCatalogRow",
    "MemoryInventoryStore",
    "OutfitState",
    "PostgresInventoryStore",
]
