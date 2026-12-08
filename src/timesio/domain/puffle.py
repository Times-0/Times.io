"""Typed puffle domain scaffold: ownership, walking state, and store ports."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Protocol

from sqlalchemy import select, update

from timesio.domain.player import PlayerRuntime
from timesio.domain.room import RoomService
from timesio.infra.models.puffle import Puffle
from timesio.infra.postgres import PostgresPort


@dataclass(frozen=True, slots=True)
class PuffleCareMeters:
    """Care meters on one owned puffle."""

    health: int
    hunger: int
    rest: int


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


class PuffleStore(Protocol):
    """Persistence port for puffle ownership + walking state."""

    async def list_owned(self, penguin_id: int) -> list[OwnedPuffle]: ...

    async def get_walking(self, penguin_id: int) -> OwnedPuffle | None: ...

    async def set_walking(self, penguin_id: int, puffle_id: int) -> OwnedPuffle | None: ...

    async def clear_walking(self, penguin_id: int) -> bool: ...


@dataclass
class MemoryPuffleStore:
    """Process-local puffle store for unit tests and early scaffolding."""

    puffles_by_penguin: dict[int, list[OwnedPuffle]] = field(default_factory=dict)

    async def list_owned(self, penguin_id: int) -> list[OwnedPuffle]:
        rows = self.puffles_by_penguin.get(penguin_id, [])
        return sorted(rows, key=lambda row: row.puffle_id)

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
            next_row = OwnedPuffle(
                puffle_id=row.puffle_id,
                penguin_id=row.penguin_id,
                puffle_type_id=row.puffle_type_id,
                name=row.name,
                care=row.care,
                walked=walked,
                adopted_at=row.adopted_at,
            )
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
            updated.append(
                OwnedPuffle(
                    puffle_id=row.puffle_id,
                    penguin_id=row.penguin_id,
                    puffle_type_id=row.puffle_type_id,
                    name=row.name,
                    care=row.care,
                    walked=False,
                    adopted_at=row.adopted_at,
                )
            )
        self.puffles_by_penguin[penguin_id] = updated
        return changed


@dataclass
class PostgresPuffleStore:
    """Postgres-backed puffle ownership and walking state."""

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


@dataclass
class PuffleService:
    """Domain façade for puffle ownership and walking-puffle runtime fields."""

    rooms: RoomService
    store: PuffleStore = field(default_factory=MemoryPuffleStore)

    def bind_rooms(self, rooms: RoomService) -> None:
        self.rooms = rooms

    async def list_owned(self, penguin_id: int) -> list[OwnedPuffle]:
        return await self.store.list_owned(penguin_id)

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


__all__ = [
    "MemoryPuffleStore",
    "OwnedPuffle",
    "PostgresPuffleStore",
    "PuffleCareMeters",
    "PuffleService",
    "PuffleStore",
]
