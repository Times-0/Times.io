"""Postgres system-of-record interfaces (SQLAlchemy async)."""

from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Protocol

from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy.orm import DeclarativeBase


class Base(DeclarativeBase):
    """ORM declarative base for the green Times.io schema."""


class PostgresPort(Protocol):
    """Minimal port used by domain services; unit tests can fake this."""

    @asynccontextmanager
    def session(self) -> AsyncIterator[AsyncSession]:
        ...


class AsyncPostgres:
    """Thin wrapper around SQLAlchemy async engine + session factory."""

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

    async def dispose(self) -> None:
        await self._engine.dispose()


class FakePostgres:
    """In-memory stand-in so room/world tests never need a live DB."""

    def __init__(self) -> None:
        self.closed = False

    @asynccontextmanager
    async def session(self) -> AsyncIterator[None]:
        yield None

    async def dispose(self) -> None:
        self.closed = True
