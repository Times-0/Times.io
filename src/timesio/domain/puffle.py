"""Typed puffle domain: ownership, walking state, care meters, adopt."""

from __future__ import annotations

import time
from dataclasses import dataclass, field, replace
from datetime import UTC, datetime
from typing import Protocol

from sqlalchemy import select, update
from sqlalchemy.dialects.postgresql import insert as pg_insert

from timesio.domain.player import PlayerRuntime
from timesio.domain.room import RoomService
from timesio.enums import DigTreasureKind, PuffleCareKind
from timesio.errors import DomainError, WireError
from timesio.infra.models.puffle import OwnedPuffleCareItem, Puffle
from timesio.infra.postgres import PostgresPort

CARE_METER_MAX = 100
ADOPT_COST = 800
FEED_COST = 10
TREAT_COST = 5
BATH_COST = 5
PUFFLE_NAME_MIN = 1
PUFFLE_NAME_MAX = 12
CARE_ITEM_MAX_QUANTITY = 100
IGLOO_PUFFLE_CAP = 10
DIG_COOLDOWN_SECONDS = 120
DIG_SUCCESS_METER_FLOOR = 150
DIG_COIN_BASE = 10
DIG_COIN_MAX = 100
DIG_GOLD_NUGGET_QTY = 1
GOLD_PUFFLE_NUGGET_THRESHOLD = 15
GOLD_OBERRY_ITEM_ID = 126
CARE_STATION_MENU_OPTIONS: tuple[str, ...] = ("1|2", "3")


class PuffleCareError(DomainError):
    """Puffle care-item / name-check failure with optional wire mapping."""

    def __init__(self, message: str, *, wire: WireError | None = None) -> None:
        self.wire = wire
        super().__init__(message)


@dataclass(frozen=True, slots=True)
class CareItemDef:
    """Code-seeded care-item catalog row (clean-room deltas on Times.io meters)."""

    item_id: int
    cost: int
    hunger_delta: int = 0
    health_delta: int = 0
    rest_delta: int = 0
    max_quantity: int = CARE_ITEM_MAX_QUANTITY


# Minimal care-item catalog (ids aligned with common client care-station items).
CARE_ITEM_CATALOG: dict[int, CareItemDef] = {
    1: CareItemDef(item_id=1, cost=FEED_COST, hunger_delta=15, health_delta=5),
    2: CareItemDef(item_id=2, cost=TREAT_COST, hunger_delta=10),
    3: CareItemDef(item_id=3, cost=BATH_COST, rest_delta=15, health_delta=5),
    37: CareItemDef(item_id=37, cost=0, rest_delta=20),
    # Gold O'Berry — enables gold nugget digs (clean-room; wire id from CP clients).
    GOLD_OBERRY_ITEM_ID: CareItemDef(
        item_id=GOLD_OBERRY_ITEM_ID,
        cost=0,
        health_delta=5,
    ),
}


@dataclass(frozen=True, slots=True)
class OwnedCareItem:
    """Owned care-item stack snapshot."""

    item_id: int
    quantity: int


@dataclass(frozen=True, slots=True)
class CareDeliveryOutcome:
    """Result of delivering a care item to an owned puffle."""

    puffle: OwnedPuffle
    celebration: bool
    item_id: int
    gold_oberry: bool = False


@dataclass(frozen=True, slots=True)
class DigOutcome:
    """Result of a walking-puffle dig attempt."""

    puffle_id: int
    nodig: bool = False
    treasure: DigTreasureKind | None = None
    item_id: int = 0
    quantity: int = 0
    first_dig: bool = False
    nuggets: int = 0


@dataclass(frozen=True, slots=True)
class PuffleCareMeters:
    """Care meters on one owned puffle."""

    health: int
    hunger: int
    rest: int

    def clamped(self) -> PuffleCareMeters:
        return PuffleCareMeters(
            health=_clamp_meter(self.health),
            hunger=_clamp_meter(self.hunger),
            rest=_clamp_meter(self.rest),
        )


@dataclass(frozen=True, slots=True)
class OwnedPuffle:
    """Owned puffle snapshot used by domain/service code."""

    puffle_id: int
    penguin_id: int
    puffle_type_id: int
    name: str
    care: PuffleCareMeters
    walked: bool
    adopted_at: datetime
    backyard: bool = False
    hat: int = 0
    has_dug: bool = False


@dataclass(frozen=True, slots=True)
class CareOutcome:
    """Result of a care mutation (meters + optional coin cost)."""

    puffle: OwnedPuffle
    cost: int
    play_type: int = 0


def _clamp_meter(value: int) -> int:
    return max(0, min(CARE_METER_MAX, int(value)))


def apply_care(care: PuffleCareMeters, kind: PuffleCareKind) -> tuple[PuffleCareMeters, int, int]:
    """Deterministic care deltas (clean-room; no random). Returns meters, cost, play_type."""
    health, hunger, rest = care.health, care.hunger, care.rest
    cost = 0
    play_type = 0
    if kind is PuffleCareKind.FEED:
        hunger += 15
        health += 5
        cost = FEED_COST
    elif kind is PuffleCareKind.PLAY:
        hunger -= 15
        rest -= 15
        health = (hunger + rest) // 2
        play_type = 1 if care.rest > 80 else 0
    elif kind is PuffleCareKind.REST:
        hunger += 10
        rest += 20
        health = max(health, (hunger + rest) // 2)
    elif kind is PuffleCareKind.TREAT:
        hunger += 10
        cost = TREAT_COST
    elif kind is PuffleCareKind.BATH:
        rest += 15
        health += 5
        cost = BATH_COST
    else:
        raise ValueError(f"unsupported care kind: {kind!r}")
    return PuffleCareMeters(health=health, hunger=hunger, rest=rest).clamped(), cost, play_type


def apply_care_item(
    care: PuffleCareMeters,
    item: CareItemDef,
) -> PuffleCareMeters:
    """Apply catalog deltas to meters (deterministic, clamped)."""
    return PuffleCareMeters(
        health=care.health + item.health_delta,
        hunger=care.hunger + item.hunger_delta,
        rest=care.rest + item.rest_delta,
    ).clamped()


def check_puffle_name(name: str) -> bool:
    """Clean-room adopt-name gate: letters only, length in [1, 12]."""
    cleaned = name.strip()
    return PUFFLE_NAME_MIN <= len(cleaned) <= PUFFLE_NAME_MAX and cleaned.isalpha()


def care_item(item_id: int) -> CareItemDef | None:
    return CARE_ITEM_CATALOG.get(item_id)


class PuffleStore(Protocol):
    """Persistence port for puffle ownership + walking + care."""

    async def list_owned(self, penguin_id: int) -> list[OwnedPuffle]: ...

    async def get_owned(self, penguin_id: int, puffle_id: int) -> OwnedPuffle | None: ...

    async def get_walking(self, penguin_id: int) -> OwnedPuffle | None: ...

    async def set_walking(self, penguin_id: int, puffle_id: int) -> OwnedPuffle | None: ...

    async def clear_walking(self, penguin_id: int) -> bool: ...

    async def update_care(
        self,
        penguin_id: int,
        puffle_id: int,
        care: PuffleCareMeters,
    ) -> OwnedPuffle | None: ...

    async def set_backyard(
        self,
        penguin_id: int,
        puffle_id: int,
        *,
        backyard: bool,
    ) -> OwnedPuffle | None: ...

    async def set_hat(
        self,
        penguin_id: int,
        puffle_id: int,
        hat: int,
    ) -> OwnedPuffle | None: ...

    async def mark_dug(self, penguin_id: int, puffle_id: int) -> OwnedPuffle | None: ...

    async def delete(self, penguin_id: int, puffle_id: int) -> bool: ...

    async def adopt(
        self,
        penguin_id: int,
        *,
        puffle_type_id: int,
        name: str,
        care: PuffleCareMeters | None = None,
    ) -> OwnedPuffle: ...


class CareItemStore(Protocol):
    """Persistence port for owned puffle care-item stacks."""

    async def list_items(self, penguin_id: int) -> list[OwnedCareItem]: ...

    async def quantity(self, penguin_id: int, item_id: int) -> int: ...

    async def add(self, penguin_id: int, item_id: int, amount: int = 1) -> int: ...

    async def consume(self, penguin_id: int, item_id: int, amount: int = 1) -> bool: ...


@dataclass
class MemoryPuffleStore:
    """Process-local puffle store for unit tests and early scaffolding."""

    puffles_by_penguin: dict[int, list[OwnedPuffle]] = field(default_factory=dict)
    _next_id: int = 1

    async def list_owned(self, penguin_id: int) -> list[OwnedPuffle]:
        rows = self.puffles_by_penguin.get(penguin_id, [])
        return sorted(rows, key=lambda row: row.puffle_id)

    async def get_owned(self, penguin_id: int, puffle_id: int) -> OwnedPuffle | None:
        for row in self.puffles_by_penguin.get(penguin_id, []):
            if row.puffle_id == puffle_id:
                return row
        return None

    async def get_walking(self, penguin_id: int) -> OwnedPuffle | None:
        for row in self.puffles_by_penguin.get(penguin_id, []):
            if row.walked:
                return row
        return None

    async def set_walking(self, penguin_id: int, puffle_id: int) -> OwnedPuffle | None:
        rows = self.puffles_by_penguin.get(penguin_id, [])
        target: OwnedPuffle | None = None
        for row in rows:
            if row.puffle_id == puffle_id:
                target = row
                break
        if target is None:
            return None
        updated: list[OwnedPuffle] = []
        selected: OwnedPuffle | None = None
        for row in rows:
            walked = row.puffle_id == puffle_id
            next_row = replace(row, walked=walked)
            if walked:
                selected = next_row
            updated.append(next_row)
        self.puffles_by_penguin[penguin_id] = updated
        return selected

    async def clear_walking(self, penguin_id: int) -> bool:
        rows = self.puffles_by_penguin.get(penguin_id, [])
        changed = False
        updated: list[OwnedPuffle] = []
        for row in rows:
            if row.walked:
                changed = True
            updated.append(replace(row, walked=False))
        self.puffles_by_penguin[penguin_id] = updated
        return changed

    async def update_care(
        self,
        penguin_id: int,
        puffle_id: int,
        care: PuffleCareMeters,
    ) -> OwnedPuffle | None:
        return await self._replace(penguin_id, puffle_id, care=care.clamped())

    async def set_backyard(
        self,
        penguin_id: int,
        puffle_id: int,
        *,
        backyard: bool,
    ) -> OwnedPuffle | None:
        return await self._replace(penguin_id, puffle_id, backyard=backyard)

    async def set_hat(
        self,
        penguin_id: int,
        puffle_id: int,
        hat: int,
    ) -> OwnedPuffle | None:
        return await self._replace(penguin_id, puffle_id, hat=max(0, int(hat)))

    async def mark_dug(self, penguin_id: int, puffle_id: int) -> OwnedPuffle | None:
        return await self._replace(penguin_id, puffle_id, has_dug=True)

    async def delete(self, penguin_id: int, puffle_id: int) -> bool:
        rows = self.puffles_by_penguin.get(penguin_id, [])
        kept = [row for row in rows if row.puffle_id != puffle_id]
        if len(kept) == len(rows):
            return False
        self.puffles_by_penguin[penguin_id] = kept
        return True

    async def _replace(
        self,
        penguin_id: int,
        puffle_id: int,
        **changes: object,
    ) -> OwnedPuffle | None:
        rows = self.puffles_by_penguin.get(penguin_id, [])
        updated: list[OwnedPuffle] = []
        selected: OwnedPuffle | None = None
        for row in rows:
            if row.puffle_id == puffle_id:
                selected = replace(row, **changes)  # type: ignore[arg-type]
                updated.append(selected)
            else:
                updated.append(row)
        if selected is None:
            return None
        self.puffles_by_penguin[penguin_id] = updated
        return selected

    async def adopt(
        self,
        penguin_id: int,
        *,
        puffle_type_id: int,
        name: str,
        care: PuffleCareMeters | None = None,
    ) -> OwnedPuffle:
        meters = (care or PuffleCareMeters(100, 100, 100)).clamped()
        row = OwnedPuffle(
            puffle_id=self._next_id,
            penguin_id=penguin_id,
            puffle_type_id=puffle_type_id,
            name=name,
            care=meters,
            walked=False,
            adopted_at=datetime.now(tz=UTC),
        )
        self._next_id += 1
        bucket = self.puffles_by_penguin.setdefault(penguin_id, [])
        bucket.append(row)
        return row


@dataclass
class PostgresPuffleStore:
    """Postgres-backed puffle ownership, walking state, and care."""

    postgres: PostgresPort

    @staticmethod
    def _to_owned(row: Puffle) -> OwnedPuffle:
        return OwnedPuffle(
            puffle_id=int(row.id),
            penguin_id=int(row.penguin_id),
            puffle_type_id=int(row.puffle_type_id),
            name=row.name,
            care=PuffleCareMeters(
                health=int(row.health),
                hunger=int(row.hunger),
                rest=int(row.rest),
            ),
            walked=bool(row.walked),
            adopted_at=row.adopted_at,
            backyard=bool(row.backyard),
            hat=int(row.hat),
            has_dug=bool(row.has_dug),
        )

    async def list_owned(self, penguin_id: int) -> list[OwnedPuffle]:
        stmt = (
            select(Puffle)
            .where(Puffle.penguin_id == penguin_id)
            .order_by(Puffle.id.asc())
        )
        async with self.postgres.session() as session:
            rows = (await session.scalars(stmt)).all()
        return [self._to_owned(row) for row in rows]

    async def get_owned(self, penguin_id: int, puffle_id: int) -> OwnedPuffle | None:
        async with self.postgres.session() as session:
            row = await session.get(Puffle, puffle_id)
        if row is None or int(row.penguin_id) != penguin_id:
            return None
        return self._to_owned(row)

    async def get_walking(self, penguin_id: int) -> OwnedPuffle | None:
        stmt = (
            select(Puffle)
            .where(
                Puffle.penguin_id == penguin_id,
                Puffle.walked.is_(True),
            )
            .order_by(Puffle.id.asc())
            .limit(1)
        )
        async with self.postgres.session() as session:
            row = await session.scalar(stmt)
        if row is None:
            return None
        return self._to_owned(row)

    async def set_walking(self, penguin_id: int, puffle_id: int) -> OwnedPuffle | None:
        async with self.postgres.session() as session, session.begin():
            target = await session.get(Puffle, puffle_id)
            if target is None or int(target.penguin_id) != penguin_id:
                return None
            await session.execute(
                update(Puffle)
                .where(Puffle.penguin_id == penguin_id)
                .values(walked=False)
            )
            target.walked = True
            await session.flush()
            return self._to_owned(target)

    async def clear_walking(self, penguin_id: int) -> bool:
        if await self.get_walking(penguin_id) is None:
            return False
        async with self.postgres.session() as session, session.begin():
            await session.execute(
                update(Puffle)
                .where(
                    Puffle.penguin_id == penguin_id,
                    Puffle.walked.is_(True),
                )
                .values(walked=False)
            )
            return True

    async def update_care(
        self,
        penguin_id: int,
        puffle_id: int,
        care: PuffleCareMeters,
    ) -> OwnedPuffle | None:
        meters = care.clamped()
        async with self.postgres.session() as session, session.begin():
            target = await session.get(Puffle, puffle_id)
            if target is None or int(target.penguin_id) != penguin_id:
                return None
            target.health = meters.health
            target.hunger = meters.hunger
            target.rest = meters.rest
            await session.flush()
            return self._to_owned(target)

    async def set_backyard(
        self,
        penguin_id: int,
        puffle_id: int,
        *,
        backyard: bool,
    ) -> OwnedPuffle | None:
        async with self.postgres.session() as session, session.begin():
            target = await session.get(Puffle, puffle_id)
            if target is None or int(target.penguin_id) != penguin_id:
                return None
            target.backyard = backyard
            await session.flush()
            return self._to_owned(target)

    async def set_hat(
        self,
        penguin_id: int,
        puffle_id: int,
        hat: int,
    ) -> OwnedPuffle | None:
        async with self.postgres.session() as session, session.begin():
            target = await session.get(Puffle, puffle_id)
            if target is None or int(target.penguin_id) != penguin_id:
                return None
            target.hat = max(0, int(hat))
            await session.flush()
            return self._to_owned(target)

    async def mark_dug(self, penguin_id: int, puffle_id: int) -> OwnedPuffle | None:
        async with self.postgres.session() as session, session.begin():
            target = await session.get(Puffle, puffle_id)
            if target is None or int(target.penguin_id) != penguin_id:
                return None
            target.has_dug = True
            await session.flush()
            return self._to_owned(target)

    async def delete(self, penguin_id: int, puffle_id: int) -> bool:
        async with self.postgres.session() as session, session.begin():
            target = await session.get(Puffle, puffle_id)
            if target is None or int(target.penguin_id) != penguin_id:
                return False
            await session.delete(target)
            return True

    async def adopt(
        self,
        penguin_id: int,
        *,
        puffle_type_id: int,
        name: str,
        care: PuffleCareMeters | None = None,
    ) -> OwnedPuffle:
        meters = (care or PuffleCareMeters(100, 100, 100)).clamped()
        async with self.postgres.session() as session, session.begin():
            row = Puffle(
                penguin_id=penguin_id,
                puffle_type_id=puffle_type_id,
                name=name,
                health=meters.health,
                hunger=meters.hunger,
                rest=meters.rest,
                walked=False,
                backyard=False,
                hat=0,
                has_dug=False,
            )
            session.add(row)
            await session.flush()
            return self._to_owned(row)


@dataclass
class MemoryCareItemStore:
    """Process-local care-item stacks for tests / early scaffolding."""

    items: dict[int, dict[int, int]] = field(default_factory=dict)

    async def list_items(self, penguin_id: int) -> list[OwnedCareItem]:
        bag = self.items.get(penguin_id, {})
        return [
            OwnedCareItem(item_id=item_id, quantity=qty)
            for item_id, qty in sorted(bag.items())
            if qty > 0
        ]

    async def quantity(self, penguin_id: int, item_id: int) -> int:
        return int(self.items.get(penguin_id, {}).get(item_id, 0))

    async def add(self, penguin_id: int, item_id: int, amount: int = 1) -> int:
        bag = self.items.setdefault(penguin_id, {})
        bag[item_id] = int(bag.get(item_id, 0)) + amount
        return bag[item_id]

    async def consume(self, penguin_id: int, item_id: int, amount: int = 1) -> bool:
        bag = self.items.get(penguin_id)
        if bag is None:
            return False
        have = int(bag.get(item_id, 0))
        if have < amount:
            return False
        remaining = have - amount
        if remaining <= 0:
            bag.pop(item_id, None)
        else:
            bag[item_id] = remaining
        return True


@dataclass
class PostgresCareItemStore:
    """Postgres-backed care-item stacks (``owned_puffle_care_items``)."""

    postgres: PostgresPort

    async def list_items(self, penguin_id: int) -> list[OwnedCareItem]:
        async with self.postgres.session() as session:
            rows = (
                await session.scalars(
                    select(OwnedPuffleCareItem)
                    .where(
                        OwnedPuffleCareItem.penguin_id == penguin_id,
                        OwnedPuffleCareItem.quantity > 0,
                    )
                    .order_by(OwnedPuffleCareItem.item_id.asc())
                )
            ).all()
        return [
            OwnedCareItem(item_id=int(row.item_id), quantity=int(row.quantity))
            for row in rows
        ]

    async def quantity(self, penguin_id: int, item_id: int) -> int:
        async with self.postgres.session() as session:
            row = await session.get(OwnedPuffleCareItem, (penguin_id, item_id))
        if row is None:
            return 0
        return int(row.quantity)

    async def add(self, penguin_id: int, item_id: int, amount: int = 1) -> int:
        async with self.postgres.session() as session, session.begin():
            stmt = (
                pg_insert(OwnedPuffleCareItem)
                .values(penguin_id=penguin_id, item_id=item_id, quantity=amount)
                .on_conflict_do_update(
                    index_elements=["penguin_id", "item_id"],
                    set_={
                        "quantity": OwnedPuffleCareItem.quantity + amount,
                        "updated_at": datetime.now(tz=UTC),
                    },
                )
                .returning(OwnedPuffleCareItem.quantity)
            )
            result = await session.execute(stmt)
            return int(result.scalar_one())

    async def consume(self, penguin_id: int, item_id: int, amount: int = 1) -> bool:
        async with self.postgres.session() as session, session.begin():
            row = await session.get(OwnedPuffleCareItem, (penguin_id, item_id))
            if row is None or int(row.quantity) < amount:
                return False
            remaining = int(row.quantity) - amount
            if remaining <= 0:
                await session.delete(row)
            else:
                row.quantity = remaining
                row.updated_at = datetime.now(tz=UTC)
            await session.flush()
            return True


@dataclass
class PuffleService:
    """Domain façade for puffle ownership, walking, care, dig, backyard, and adopt."""

    rooms: RoomService
    store: PuffleStore = field(default_factory=MemoryPuffleStore)
    care_items: CareItemStore = field(default_factory=MemoryCareItemStore)
    handlers: dict[int, bool] = field(default_factory=dict)
    can_dig_gold: dict[int, bool] = field(default_factory=dict)
    nuggets: dict[int, int] = field(default_factory=dict)
    dig_last_at: dict[int, float] = field(default_factory=dict)

    def bind_rooms(self, rooms: RoomService) -> None:
        self.rooms = rooms

    async def list_owned(self, penguin_id: int) -> list[OwnedPuffle]:
        return await self.store.list_owned(penguin_id)

    async def get_owned(self, penguin_id: int, puffle_id: int) -> OwnedPuffle | None:
        return await self.store.get_owned(penguin_id, puffle_id)

    async def hydrate_player(self, player: PlayerRuntime) -> OwnedPuffle | None:
        walking = await self.store.get_walking(player.penguin_id)
        if walking is None:
            return None
        player.walking_puffle_id = walking.puffle_id
        player.walking_puffle_type = walking.puffle_type_id
        return walking

    async def set_walking(self, player: PlayerRuntime, puffle_id: int) -> OwnedPuffle | None:
        walking = await self.store.set_walking(player.penguin_id, puffle_id)
        if walking is None:
            return None
        player.walking_puffle_id = walking.puffle_id
        player.walking_puffle_type = walking.puffle_type_id
        return walking

    async def clear_walking(self, player: PlayerRuntime) -> bool:
        changed = await self.store.clear_walking(player.penguin_id)
        player.walking_puffle_id = 0
        player.walking_puffle_type = 0
        self.can_dig_gold[player.penguin_id] = False
        return changed

    async def set_walking_flag(
        self,
        player: PlayerRuntime,
        puffle_id: int,
        *,
        walking: bool,
    ) -> OwnedPuffle | None:
        """Start or stop walking a specific owned puffle."""
        owned = await self.store.get_owned(player.penguin_id, puffle_id)
        if owned is None:
            return None
        if walking:
            result = await self.set_walking(player, puffle_id)
            self.can_dig_gold[player.penguin_id] = False
            return result
        current = await self.store.get_walking(player.penguin_id)
        if current is not None and current.puffle_id == puffle_id:
            await self.clear_walking(player)
            return replace(owned, walked=False)
        return replace(owned, walked=False)

    async def apply_care(
        self,
        penguin_id: int,
        puffle_id: int,
        kind: PuffleCareKind,
    ) -> CareOutcome | None:
        owned = await self.store.get_owned(penguin_id, puffle_id)
        if owned is None:
            return None
        meters, cost, play_type = apply_care(owned.care, kind)
        updated = await self.store.update_care(penguin_id, puffle_id, meters)
        if updated is None:
            return None
        return CareOutcome(puffle=updated, cost=cost, play_type=play_type)

    async def list_care_items(self, penguin_id: int) -> list[OwnedCareItem]:
        return await self.care_items.list_items(penguin_id)

    async def buy_care_item(self, penguin_id: int, item_id: int) -> OwnedCareItem:
        """Add one catalog care item to the penguin's stack (caller debits coins)."""
        item = care_item(item_id)
        if item is None:
            raise PuffleCareError("unknown care item", wire=WireError.ITEM_NOT_FOUND)
        have = await self.care_items.quantity(penguin_id, item_id)
        if have >= item.max_quantity:
            raise PuffleCareError("care item at max quantity", wire=WireError.MAX_QUANTITY)
        quantity = await self.care_items.add(penguin_id, item_id, 1)
        return OwnedCareItem(item_id=item_id, quantity=quantity)

    async def deliver_care_item(
        self,
        penguin_id: int,
        puffle_id: int,
        item_id: int,
    ) -> CareDeliveryOutcome | None:
        """Consume a care item (unless free) and apply meter deltas."""
        item = care_item(item_id)
        if item is None:
            return None
        owned = await self.store.get_owned(penguin_id, puffle_id)
        if owned is None:
            return None
        if item.cost > 0 and not await self.care_items.consume(penguin_id, item_id, 1):
            return None
        meters = apply_care_item(owned.care, item)
        updated = await self.store.update_care(penguin_id, puffle_id, meters)
        if updated is None:
            return None
        celebration = (
            updated.care.health
            == updated.care.hunger
            == updated.care.rest
            == CARE_METER_MAX
        )
        gold_oberry = item_id == GOLD_OBERRY_ITEM_ID
        if gold_oberry:
            self.can_dig_gold[penguin_id] = True
        return CareDeliveryOutcome(
            puffle=updated,
            celebration=celebration,
            item_id=item_id,
            gold_oberry=gold_oberry,
        )

    def is_puffle_handler(self, penguin_id: int) -> bool:
        return bool(self.handlers.get(penguin_id, False))

    def set_puffle_handler(self, penguin_id: int, *, enabled: bool = True) -> None:
        self.handlers[penguin_id] = enabled

    def dig_cooldown_remaining(self, penguin_id: int, *, now: float | None = None) -> int:
        """Seconds left on dig cooldown (0 when ready)."""
        last = self.dig_last_at.get(penguin_id)
        if last is None:
            return 0
        stamp = time.time() if now is None else now
        remaining = DIG_COOLDOWN_SECONDS - (stamp - last)
        return max(0, int(remaining))

    def nugget_balance(self, penguin_id: int) -> int:
        return int(self.nuggets.get(penguin_id, 0))

    async def dig(
        self,
        penguin_id: int,
        *,
        on_command: bool = False,
        now: float | None = None,
    ) -> DigOutcome | None:
        """Deterministic walking-puffle dig (clean-room coin / gold rewards)."""
        walking = await self.store.get_walking(penguin_id)
        if walking is None:
            return None

        meter_sum = walking.care.health + walking.care.hunger + walking.care.rest
        if not on_command and meter_sum < DIG_SUCCESS_METER_FLOOR:
            return DigOutcome(puffle_id=walking.puffle_id, nodig=True)

        stamp = time.time() if now is None else now
        self.dig_last_at[penguin_id] = stamp
        first_dig = not walking.has_dug
        await self.store.mark_dug(penguin_id, walking.puffle_id)

        if self.can_dig_gold.get(penguin_id, False):
            qty = DIG_GOLD_NUGGET_QTY
            total = self.nugget_balance(penguin_id) + qty
            self.nuggets[penguin_id] = total
            return DigOutcome(
                puffle_id=walking.puffle_id,
                treasure=DigTreasureKind.GOLDEN,
                item_id=1,
                quantity=qty,
                first_dig=first_dig,
                nuggets=total,
            )

        quantity = min(DIG_COIN_MAX, DIG_COIN_BASE + meter_sum // 10)
        return DigOutcome(
            puffle_id=walking.puffle_id,
            treasure=DigTreasureKind.COINS,
            item_id=0,
            quantity=quantity,
            first_dig=first_dig,
            nuggets=self.nugget_balance(penguin_id),
        )

    def can_reveal_gold_puffle(self, penguin_id: int) -> bool:
        return (
            bool(self.can_dig_gold.get(penguin_id, False))
            and self.nugget_balance(penguin_id) >= GOLD_PUFFLE_NUGGET_THRESHOLD
        )

    async def igloo_puffle_count(
        self,
        penguin_id: int,
        *,
        exclude_puffle_id: int | None = None,
    ) -> int:
        rows = await self.store.list_owned(penguin_id)
        return sum(
            1
            for row in rows
            if not row.backyard and row.puffle_id != exclude_puffle_id
        )

    async def swap_place(
        self,
        penguin_id: int,
        puffle_id: int,
        *,
        backyard: bool,
    ) -> OwnedPuffle | None:
        """Move an owned puffle between igloo and backyard."""
        owned = await self.store.get_owned(penguin_id, puffle_id)
        if owned is None:
            return None
        if not backyard:
            count = await self.igloo_puffle_count(
                penguin_id,
                exclude_puffle_id=puffle_id,
            )
            if count >= IGLOO_PUFFLE_CAP:
                raise PuffleCareError(
                    "igloo puffle cap reached",
                    wire=WireError.MAX_IGLOO_PUFFLES,
                )
        return await self.store.set_backyard(
            penguin_id,
            puffle_id,
            backyard=backyard,
        )

    async def walk_swap(
        self,
        player: PlayerRuntime,
        puffle_id: int,
        *,
        park_previous_in_backyard: bool,
    ) -> OwnedPuffle | None:
        """Switch the walking puffle; optionally park the previous walker in backyard."""
        target = await self.store.get_owned(player.penguin_id, puffle_id)
        if target is None:
            return None
        current = await self.store.get_walking(player.penguin_id)
        if current is not None and current.puffle_id == puffle_id:
            return current
        if current is not None and park_previous_in_backyard:
            await self.store.set_backyard(
                player.penguin_id,
                current.puffle_id,
                backyard=True,
            )
        result = await self.set_walking(player, puffle_id)
        self.can_dig_gold[player.penguin_id] = False
        if result is None:
            return None
        # Leave backyard when taken for a walk.
        if result.backyard:
            parked = await self.store.set_backyard(
                player.penguin_id,
                result.puffle_id,
                backyard=False,
            )
            return parked or result
        return result

    async def set_hat(
        self,
        penguin_id: int,
        puffle_id: int,
        hat: int,
    ) -> OwnedPuffle | None:
        if hat < 0:
            return None
        if hat > 0:
            have = await self.care_items.quantity(penguin_id, hat)
            if have <= 0:
                return None
        return await self.store.set_hat(penguin_id, puffle_id, hat)

    async def return_puffle(
        self,
        player: PlayerRuntime,
        puffle_id: int,
    ) -> bool:
        """Release an owned puffle (``prp``)."""
        owned = await self.store.get_owned(player.penguin_id, puffle_id)
        if owned is None:
            return False
        if owned.walked:
            await self.clear_walking(player)
        return await self.store.delete(player.penguin_id, puffle_id)

    async def adopt(
        self,
        penguin_id: int,
        *,
        puffle_type_id: int,
        name: str,
    ) -> OwnedPuffle:
        cleaned = name.strip()[:16]
        if not cleaned:
            raise ValueError("puffle name required")
        if puffle_type_id < 0:
            raise ValueError("puffle type id must be non-negative")
        return await self.store.adopt(
            penguin_id,
            puffle_type_id=puffle_type_id,
            name=cleaned,
        )


__all__ = [
    "ADOPT_COST",
    "BATH_COST",
    "CARE_ITEM_CATALOG",
    "CARE_ITEM_MAX_QUANTITY",
    "CARE_METER_MAX",
    "CARE_STATION_MENU_OPTIONS",
    "DIG_COOLDOWN_SECONDS",
    "DIG_COIN_BASE",
    "DIG_COIN_MAX",
    "DIG_GOLD_NUGGET_QTY",
    "DIG_SUCCESS_METER_FLOOR",
    "GOLD_OBERRY_ITEM_ID",
    "GOLD_PUFFLE_NUGGET_THRESHOLD",
    "IGLOO_PUFFLE_CAP",
    "CareDeliveryOutcome",
    "CareItemDef",
    "CareItemStore",
    "CareOutcome",
    "DigOutcome",
    "FEED_COST",
    "MemoryCareItemStore",
    "MemoryPuffleStore",
    "OwnedCareItem",
    "OwnedPuffle",
    "PUFFLE_NAME_MAX",
    "PUFFLE_NAME_MIN",
    "PostgresCareItemStore",
    "PostgresPuffleStore",
    "PuffleCareError",
    "PuffleCareMeters",
    "PuffleService",
    "PuffleStore",
    "TREAT_COST",
    "apply_care",
    "apply_care_item",
    "care_item",
    "check_puffle_name",
]
