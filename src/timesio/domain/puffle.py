"""Typed puffle domain: ownership, walking state, care meters, adopt."""

from __future__ import annotations

from dataclasses import dataclass, field, replace
from datetime import UTC, datetime
from typing import Protocol

from sqlalchemy import select, update

from timesio.domain.player import PlayerRuntime
from timesio.domain.room import RoomService
from timesio.enums import PuffleCareKind
from timesio.infra.models.puffle import Puffle
from timesio.infra.postgres import PostgresPort

CARE_METER_MAX = 100
ADOPT_COST = 800
FEED_COST = 10
TREAT_COST = 5
BATH_COST = 5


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

    async def adopt(
        self,
        penguin_id: int,
        *,
        puffle_type_id: int,
        name: str,
        care: PuffleCareMeters | None = None,
    ) -> OwnedPuffle: ...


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
        rows = self.puffles_by_penguin.get(penguin_id, [])
        updated: list[OwnedPuffle] = []
        selected: OwnedPuffle | None = None
        for row in rows:
            if row.puffle_id == puffle_id:
                selected = replace(row, care=care.clamped())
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
            )
            session.add(row)
            await session.flush()
            return self._to_owned(row)


@dataclass
class PuffleService:
    """Domain façade for puffle ownership, walking, care, and adopt."""

    rooms: RoomService
    store: PuffleStore = field(default_factory=MemoryPuffleStore)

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
            return await self.set_walking(player, puffle_id)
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
    "CARE_METER_MAX",
    "CareOutcome",
    "FEED_COST",
    "MemoryPuffleStore",
    "OwnedPuffle",
    "PostgresPuffleStore",
    "PuffleCareMeters",
    "PuffleService",
    "PuffleStore",
    "TREAT_COST",
    "apply_care",
]
