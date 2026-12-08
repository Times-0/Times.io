"""Stamp book domain: list earned, earn new, sync recently earned."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Protocol, runtime_checkable

from sqlalchemy import select, update
from sqlalchemy.dialects.postgresql import insert as pg_insert

from timesio.enums import StampDifficulty
from timesio.errors import DomainError, WireError
from timesio.infra.models.stamp import PenguinStamp
from timesio.infra.postgres import PostgresPort


class StampError(DomainError):
    """Stamp-book domain failure with an optional wire mapping."""

    def __init__(self, message: str, *, wire: WireError | None = None) -> None:
        self.wire = wire
        super().__init__(message)


@runtime_checkable
class StampCatalogRow(Protocol):
    """Minimal stamp catalog shape for :class:`StampService`."""

    id: int
    is_active: bool


@dataclass(frozen=True, slots=True)
class StampCatalogEntry:
    """Local stamp definition used by :class:`StampService`."""

    id: int
    category_id: int = 0
    name: str = ""
    description: str | None = None
    difficulty: StampDifficulty = StampDifficulty.EASY
    is_active: bool = True


@dataclass(frozen=True, slots=True)
class EarnedStamp:
    """One penguin stamp-book entry."""

    penguin_id: int
    stamp_id: int
    earned_at: datetime
    is_recent: bool = True


class StampStore(Protocol):
    """Persistence port for earned stamps (Postgres SoR)."""

    async def list_earned(self, penguin_id: int) -> list[EarnedStamp]: ...

    async def get(self, penguin_id: int, stamp_id: int) -> EarnedStamp | None: ...

    async def earn(
        self,
        penguin_id: int,
        stamp_id: int,
        *,
        is_recent: bool = True,
        earned_at: datetime | None = None,
    ) -> EarnedStamp | None: ...

    async def consume_recent(self, penguin_id: int) -> list[int]: ...


@dataclass
class MemoryStampStore:
    """Process-local stamp book for unit tests and early scaffolding."""

    entries: dict[tuple[int, int], EarnedStamp] = field(default_factory=dict)

    async def list_earned(self, penguin_id: int) -> list[EarnedStamp]:
        rows = [row for (owner, _), row in self.entries.items() if owner == penguin_id]
        return sorted(rows, key=lambda row: row.stamp_id)

    async def get(self, penguin_id: int, stamp_id: int) -> EarnedStamp | None:
        return self.entries.get((penguin_id, stamp_id))

    async def earn(
        self,
        penguin_id: int,
        stamp_id: int,
        *,
        is_recent: bool = True,
        earned_at: datetime | None = None,
    ) -> EarnedStamp | None:
        key = (penguin_id, stamp_id)
        if key in self.entries:
            return None
        entry = EarnedStamp(
            penguin_id=penguin_id,
            stamp_id=stamp_id,
            earned_at=earned_at or datetime.now(UTC),
            is_recent=is_recent,
        )
        self.entries[key] = entry
        return entry

    async def consume_recent(self, penguin_id: int) -> list[int]:
        recent_ids: list[int] = []
        for key, row in list(self.entries.items()):
            if key[0] != penguin_id or not row.is_recent:
                continue
            recent_ids.append(row.stamp_id)
            self.entries[key] = EarnedStamp(
                penguin_id=row.penguin_id,
                stamp_id=row.stamp_id,
                earned_at=row.earned_at,
                is_recent=False,
            )
        return sorted(recent_ids)


@dataclass
class PostgresStampStore:
    """Postgres-backed ``penguin_stamps`` ownership + recent sync flag."""

    postgres: PostgresPort

    @staticmethod
    def _to_entry(row: PenguinStamp) -> EarnedStamp:
        return EarnedStamp(
            penguin_id=int(row.penguin_id),
            stamp_id=int(row.stamp_id),
            earned_at=row.earned_at,
            is_recent=bool(row.is_recent),
        )

    async def list_earned(self, penguin_id: int) -> list[EarnedStamp]:
        stmt = (
            select(PenguinStamp)
            .where(PenguinStamp.penguin_id == penguin_id)
            .order_by(PenguinStamp.stamp_id.asc())
        )
        async with self.postgres.session() as session:
            rows = (await session.scalars(stmt)).all()
        return [self._to_entry(row) for row in rows]

    async def get(self, penguin_id: int, stamp_id: int) -> EarnedStamp | None:
        stmt = select(PenguinStamp).where(
            PenguinStamp.penguin_id == penguin_id,
            PenguinStamp.stamp_id == stamp_id,
        )
        async with self.postgres.session() as session:
            row = (await session.scalars(stmt)).first()
        return None if row is None else self._to_entry(row)

    async def earn(
        self,
        penguin_id: int,
        stamp_id: int,
        *,
        is_recent: bool = True,
        earned_at: datetime | None = None,
    ) -> EarnedStamp | None:
        when = earned_at or datetime.now(UTC)
        stmt = (
            pg_insert(PenguinStamp)
            .values(
                penguin_id=penguin_id,
                stamp_id=stamp_id,
                earned_at=when,
                is_recent=is_recent,
            )
            .on_conflict_do_nothing(index_elements=["penguin_id", "stamp_id"])
            .returning(PenguinStamp)
        )
        async with self.postgres.session() as session, session.begin():
            row = (await session.scalars(stmt)).first()
        return None if row is None else self._to_entry(row)

    async def consume_recent(self, penguin_id: int) -> list[int]:
        select_stmt = (
            select(PenguinStamp.stamp_id)
            .where(
                PenguinStamp.penguin_id == penguin_id,
                PenguinStamp.is_recent.is_(True),
            )
            .order_by(PenguinStamp.stamp_id.asc())
        )
        clear_stmt = (
            update(PenguinStamp)
            .where(
                PenguinStamp.penguin_id == penguin_id,
                PenguinStamp.is_recent.is_(True),
            )
            .values(is_recent=False)
        )
        async with self.postgres.session() as session, session.begin():
            ids = [int(stamp_id) for stamp_id in (await session.scalars(select_stmt)).all()]
            if ids:
                await session.execute(clear_stmt)
        return ids


def _as_catalog_entry(row: StampCatalogRow) -> StampCatalogEntry:
    category_id = int(getattr(row, "category_id", 0) or 0)
    name = getattr(row, "name", "")
    description = getattr(row, "description", None)
    difficulty = getattr(row, "difficulty", StampDifficulty.EASY)
    if not isinstance(difficulty, StampDifficulty):
        difficulty = StampDifficulty(str(difficulty))
    return StampCatalogEntry(
        id=int(row.id),
        category_id=category_id,
        name=str(name) if name is not None else "",
        description=None if description is None else str(description),
        difficulty=difficulty,
        is_active=bool(row.is_active),
    )


@dataclass
class StampService:
    """Domain façade: catalog-backed earn + stamp book list / recent sync."""

    store: StampStore = field(default_factory=MemoryStampStore)
    catalog: dict[int, StampCatalogEntry] = field(default_factory=dict)

    def bind_catalog(
        self,
        stamps: Mapping[int, StampCatalogRow] | Sequence[StampCatalogRow],
    ) -> None:
        rows: Sequence[StampCatalogRow] = (
            tuple(stamps.values()) if isinstance(stamps, Mapping) else stamps
        )
        self.catalog = {
            entry.id: entry
            for entry in (_as_catalog_entry(row) for row in rows)
            if entry.is_active
        }

    def definition(self, stamp_id: int) -> StampCatalogEntry | None:
        return self.catalog.get(stamp_id)

    async def list_earned(self, penguin_id: int) -> list[EarnedStamp]:
        return await self.store.list_earned(penguin_id)

    async def list_stamp_ids(self, penguin_id: int) -> list[int]:
        return [row.stamp_id for row in await self.list_earned(penguin_id)]

    async def has_stamp(self, penguin_id: int, stamp_id: int) -> bool:
        return await self.store.get(penguin_id, stamp_id) is not None

    async def earn(self, penguin_id: int, stamp_id: int) -> EarnedStamp | None:
        """Award ``stamp_id``; return ``None`` when already owned.

        Raises :class:`StampError` when the stamp is unknown / inactive.
        """
        crumb = self.catalog.get(stamp_id)
        if crumb is None or not crumb.is_active:
            raise StampError(
                f"unknown stamp {stamp_id}",
                wire=WireError.ITEM_NOT_FOUND,
            )
        return await self.store.earn(penguin_id, stamp_id, is_recent=True)

    async def consume_recent(self, penguin_id: int) -> list[int]:
        """Return recently earned stamp ids and clear the recent flags (book sync)."""
        return await self.store.consume_recent(penguin_id)


__all__ = [
    "EarnedStamp",
    "MemoryStampStore",
    "PostgresStampStore",
    "StampCatalogEntry",
    "StampCatalogRow",
    "StampError",
    "StampService",
    "StampStore",
]
