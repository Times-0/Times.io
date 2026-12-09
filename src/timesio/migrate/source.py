"""Async Timeline MySQL source (SQLAlchemy + aiomysql)."""

from __future__ import annotations

from collections.abc import AsyncIterator, Mapping, Sequence
from contextlib import asynccontextmanager
from typing import Any, Protocol

from sqlalchemy import text
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)


class MysqlSourcePort(Protocol):
    """Minimal port so mappers / tests can fake Timeline MySQL."""

    @asynccontextmanager
    def session(self) -> AsyncIterator[AsyncSession]: ...

    async def fetch_dicts(
        self,
        statement: str,
        *,
        params: Mapping[str, Any] | None = None,
    ) -> list[dict[str, object]]: ...

    async def dispose(self) -> None: ...


class AsyncMysqlSource:
    """Thin OOP wrapper around SQLAlchemy async MySQL (aiomysql)."""

    def __init__(self, dsn: str, *, echo: bool = False) -> None:
        self._engine: AsyncEngine = create_async_engine(dsn, echo=echo, pool_pre_ping=True)
        self._session_factory = async_sessionmaker(
            self._engine,
            expire_on_commit=False,
            class_=AsyncSession,
        )

    @property
    def engine(self) -> AsyncEngine:
        return self._engine

    @asynccontextmanager
    async def session(self) -> AsyncIterator[AsyncSession]:
        async with self._session_factory() as session:
            yield session

    async def fetch_dicts(
        self,
        statement: str,
        *,
        params: Mapping[str, Any] | None = None,
    ) -> list[dict[str, object]]:
        async with self.session() as session:
            result = await session.execute(text(statement), params or {})
            mappings = result.mappings().all()
            return [dict(row) for row in mappings]

    async def dispose(self) -> None:
        await self._engine.dispose()


class MemoryMysqlSource:
    """In-memory Timeline stand-in for unit tests (no live MySQL)."""

    def __init__(self, tables: Mapping[str, Sequence[Mapping[str, object]]] | None = None) -> None:
        self._tables: dict[str, list[dict[str, object]]] = {
            name: [dict(row) for row in rows] for name, rows in (tables or {}).items()
        }
        self.closed = False

    def seed(self, table: str, rows: Sequence[Mapping[str, object]]) -> None:
        self._tables[table] = [dict(row) for row in rows]

    @asynccontextmanager
    async def session(self) -> AsyncIterator[None]:
        yield None

    async def fetch_dicts(
        self,
        statement: str,
        *,
        params: Mapping[str, Any] | None = None,
    ) -> list[dict[str, object]]:
        lowered = statement.lower()
        binds = dict(params or {})
        for table, rows in self._tables.items():
            # Match `FROM penguins` / `from `penguins`` styles used by mappers.
            if f"from {table}" in lowered or f"from `{table}`" in lowered:
                start = int(binds.get("offset", 0))
                limit_raw = binds.get("limit")
                sliced = rows[start:]
                if limit_raw is not None:
                    sliced = sliced[: int(limit_raw)]
                return [dict(row) for row in sliced]
        return []

    async def dispose(self) -> None:
        self.closed = True
