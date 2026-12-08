"""Ignore / block list domain: list, add, remove."""

from __future__ import annotations

from collections.abc import Awaitable, Callable, Mapping
from dataclasses import dataclass, field
from typing import Protocol

from sqlalchemy import delete, select

from timesio.errors import DomainError, WireError
from timesio.infra.models.ignore import IgnoreListEntry
from timesio.infra.models.profile import PenguinProfile
from timesio.infra.postgres import PostgresPort

NicknameLookup = Callable[[int], Awaitable[str | None]]


class IgnoreError(DomainError):
    """Ignore-list domain failure with an optional wire mapping."""

    def __init__(self, message: str, *, wire: WireError | None = None) -> None:
        self.wire = wire
        super().__init__(message)


@dataclass(frozen=True, slots=True)
class IgnoreEntry:
    """One directed ignore edge with a wire nickname snapshot."""

    penguin_id: int
    ignored_id: int
    nickname: str


class IgnoreStore(Protocol):
    """Persistence port for ignore edges (Postgres SoR)."""

    async def list_entries(self, penguin_id: int) -> list[IgnoreEntry]: ...

    async def get_entry(self, penguin_id: int, ignored_id: int) -> IgnoreEntry | None: ...

    async def add(
        self,
        penguin_id: int,
        ignored_id: int,
        *,
        nickname: str,
    ) -> IgnoreEntry: ...

    async def remove(self, penguin_id: int, ignored_id: int) -> bool: ...


@dataclass
class MemoryIgnoreStore:
    """Process-local ignore graph for unit tests and early scaffolding."""

    edges: dict[tuple[int, int], str] = field(default_factory=dict)

    async def list_entries(self, penguin_id: int) -> list[IgnoreEntry]:
        rows: list[IgnoreEntry] = []
        for (owner, ignored_id), nickname in sorted(self.edges.items()):
            if owner != penguin_id:
                continue
            rows.append(
                IgnoreEntry(
                    penguin_id=owner,
                    ignored_id=ignored_id,
                    nickname=nickname,
                )
            )
        return rows

    async def get_entry(self, penguin_id: int, ignored_id: int) -> IgnoreEntry | None:
        nickname = self.edges.get((penguin_id, ignored_id))
        if nickname is None:
            return None
        return IgnoreEntry(
            penguin_id=penguin_id,
            ignored_id=ignored_id,
            nickname=nickname,
        )

    async def add(
        self,
        penguin_id: int,
        ignored_id: int,
        *,
        nickname: str,
    ) -> IgnoreEntry:
        if penguin_id == ignored_id:
            raise IgnoreError("cannot ignore self")
        self.edges[(penguin_id, ignored_id)] = nickname
        return IgnoreEntry(
            penguin_id=penguin_id,
            ignored_id=ignored_id,
            nickname=nickname,
        )

    async def remove(self, penguin_id: int, ignored_id: int) -> bool:
        return self.edges.pop((penguin_id, ignored_id), None) is not None


@dataclass
class PostgresIgnoreStore:
    """Postgres-backed ``ignore_list`` edges; nicknames from ``penguin_profiles``."""

    postgres: PostgresPort

    async def list_entries(self, penguin_id: int) -> list[IgnoreEntry]:
        stmt = (
            select(IgnoreListEntry, PenguinProfile.nickname)
            .join(
                PenguinProfile,
                PenguinProfile.penguin_id == IgnoreListEntry.ignore_id,
            )
            .where(IgnoreListEntry.penguin_id == penguin_id)
            .order_by(IgnoreListEntry.ignore_id.asc())
        )
        async with self.postgres.session() as session:
            rows = (await session.execute(stmt)).all()
        return [
            IgnoreEntry(
                penguin_id=int(edge.penguin_id),
                ignored_id=int(edge.ignore_id),
                nickname=str(nickname),
            )
            for edge, nickname in rows
        ]

    async def get_entry(self, penguin_id: int, ignored_id: int) -> IgnoreEntry | None:
        stmt = (
            select(IgnoreListEntry, PenguinProfile.nickname)
            .join(
                PenguinProfile,
                PenguinProfile.penguin_id == IgnoreListEntry.ignore_id,
            )
            .where(
                IgnoreListEntry.penguin_id == penguin_id,
                IgnoreListEntry.ignore_id == ignored_id,
            )
        )
        async with self.postgres.session() as session:
            row = (await session.execute(stmt)).first()
        if row is None:
            return None
        edge, nickname = row
        return IgnoreEntry(
            penguin_id=int(edge.penguin_id),
            ignored_id=int(edge.ignore_id),
            nickname=str(nickname),
        )

    async def add(
        self,
        penguin_id: int,
        ignored_id: int,
        *,
        nickname: str,
    ) -> IgnoreEntry:
        if penguin_id == ignored_id:
            raise IgnoreError("cannot ignore self")
        async with self.postgres.session() as session, session.begin():
            existing = (
                await session.scalars(
                    select(IgnoreListEntry).where(
                        IgnoreListEntry.penguin_id == penguin_id,
                        IgnoreListEntry.ignore_id == ignored_id,
                    )
                )
            ).first()
            if existing is None:
                session.add(
                    IgnoreListEntry(
                        penguin_id=penguin_id,
                        ignore_id=ignored_id,
                    )
                )
                await session.flush()
        return IgnoreEntry(
            penguin_id=penguin_id,
            ignored_id=ignored_id,
            nickname=nickname,
        )

    async def remove(self, penguin_id: int, ignored_id: int) -> bool:
        stmt = delete(IgnoreListEntry).where(
            IgnoreListEntry.penguin_id == penguin_id,
            IgnoreListEntry.ignore_id == ignored_id,
        )
        async with self.postgres.session() as session, session.begin():
            result = await session.execute(stmt)
            return int(getattr(result, "rowcount", 0) or 0) > 0


@dataclass
class IgnoreService:
    """Domain façade: ignore list CRUD + nickname resolution helpers."""

    store: IgnoreStore = field(default_factory=MemoryIgnoreStore)
    nicknames: dict[int, str] = field(default_factory=dict)
    nickname_lookup: NicknameLookup | None = None

    def bind_nicknames(self, nicknames: Mapping[int, str]) -> None:
        self.nicknames = {int(pid): str(name) for pid, name in nicknames.items()}

    async def resolve_nickname(self, penguin_id: int) -> str | None:
        cached = self.nicknames.get(penguin_id)
        if cached is not None:
            return cached
        if self.nickname_lookup is not None:
            return await self.nickname_lookup(penguin_id)
        return None

    async def list_ignore(self, penguin_id: int) -> list[IgnoreEntry]:
        return await self.store.list_entries(penguin_id)

    async def is_ignored(self, penguin_id: int, ignored_id: int) -> bool:
        return await self.store.get_entry(penguin_id, ignored_id) is not None

    async def add(
        self,
        penguin_id: int,
        ignored_id: int,
        *,
        nickname: str | None = None,
    ) -> IgnoreEntry | None:
        """Add ``ignored_id``; return ``None`` when already ignored."""
        if penguin_id == ignored_id:
            raise IgnoreError("cannot ignore self")
        existing = await self.store.get_entry(penguin_id, ignored_id)
        if existing is not None:
            return None
        resolved = nickname if nickname is not None else await self.resolve_nickname(ignored_id)
        if resolved is None or not resolved:
            raise IgnoreError(f"unknown penguin {ignored_id}")
        entry = await self.store.add(penguin_id, ignored_id, nickname=resolved)
        self.nicknames.setdefault(ignored_id, resolved)
        return entry

    async def remove(self, penguin_id: int, ignored_id: int) -> bool:
        return await self.store.remove(penguin_id, ignored_id)


__all__ = [
    "IgnoreEntry",
    "IgnoreError",
    "IgnoreService",
    "IgnoreStore",
    "MemoryIgnoreStore",
    "NicknameLookup",
    "PostgresIgnoreStore",
]
