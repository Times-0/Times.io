"""Toy bag / redemption inventory + open-book room overlay."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Protocol

from sqlalchemy import delete, select
from sqlalchemy.dialects.postgresql import insert as pg_insert

from timesio.errors import DomainError, WireError
from timesio.infra.models.toy import OwnedToy
from timesio.infra.postgres import PostgresPort


class ToyError(DomainError):
    """Toy-bag domain failure with an optional wire mapping."""

    def __init__(self, message: str, *, wire: WireError | None = None) -> None:
        self.wire = wire
        super().__init__(message)


@dataclass(frozen=True, slots=True)
class OwnedToyRow:
    """One durable toy-bag entry (redemption book / toy id)."""

    penguin_id: int
    toy_id: int
    acquired_at: datetime


class ToyStore(Protocol):
    """Persistence port for toy-bag ownership (Postgres SoR)."""

    async def list_toys(self, penguin_id: int) -> list[int]: ...

    async def owns(self, penguin_id: int, toy_id: int) -> bool: ...

    async def add(self, penguin_id: int, toy_id: int) -> bool: ...

    async def remove(self, penguin_id: int, toy_id: int) -> bool: ...


@dataclass
class MemoryToyStore:
    """Process-local toy bag for unit tests and early scaffolding."""

    bags: dict[int, set[int]] = field(default_factory=dict)

    async def list_toys(self, penguin_id: int) -> list[int]:
        return sorted(self.bags.get(penguin_id, set()))

    async def owns(self, penguin_id: int, toy_id: int) -> bool:
        return toy_id in self.bags.get(penguin_id, set())

    async def add(self, penguin_id: int, toy_id: int) -> bool:
        bag = self.bags.setdefault(penguin_id, set())
        if toy_id in bag:
            return False
        bag.add(toy_id)
        return True

    async def remove(self, penguin_id: int, toy_id: int) -> bool:
        bag = self.bags.get(penguin_id)
        if bag is None or toy_id not in bag:
            return False
        bag.remove(toy_id)
        return True


@dataclass
class PostgresToyStore:
    """Postgres-backed toy bag (``owned_toys``)."""

    postgres: PostgresPort

    async def list_toys(self, penguin_id: int) -> list[int]:
        async with self.postgres.session() as session:
            result = await session.scalars(
                select(OwnedToy.toy_id)
                .where(OwnedToy.penguin_id == penguin_id)
                .order_by(OwnedToy.toy_id)
            )
            return list(result.all())

    async def owns(self, penguin_id: int, toy_id: int) -> bool:
        async with self.postgres.session() as session:
            row = await session.scalar(
                select(OwnedToy.toy_id).where(
                    OwnedToy.penguin_id == penguin_id,
                    OwnedToy.toy_id == toy_id,
                )
            )
            return row is not None

    async def add(self, penguin_id: int, toy_id: int) -> bool:
        async with self.postgres.session() as session:
            stmt = (
                pg_insert(OwnedToy)
                .values(
                    penguin_id=penguin_id,
                    toy_id=toy_id,
                    acquired_at=datetime.now(UTC),
                )
                .on_conflict_do_nothing(index_elements=["penguin_id", "toy_id"])
            )
            result = await session.execute(stmt)
            await session.commit()
            return int(getattr(result, "rowcount", 0) or 0) > 0

    async def remove(self, penguin_id: int, toy_id: int) -> bool:
        async with self.postgres.session() as session:
            result = await session.execute(
                delete(OwnedToy).where(
                    OwnedToy.penguin_id == penguin_id,
                    OwnedToy.toy_id == toy_id,
                )
            )
            await session.commit()
            return int(getattr(result, "rowcount", 0) or 0) > 0


@dataclass
class ToyService:
    """Toy bag inventory + currently open book/toy overlay.

    Ownership comes from the durable bag and/or clothing inventory (books often
    live there after redemption). Open state is hot-only on ``PlayerRuntime``.
    """

    store: ToyStore = field(default_factory=MemoryToyStore)

    async def list_bag(self, penguin_id: int) -> list[int]:
        return await self.store.list_toys(penguin_id)

    async def add_to_bag(self, penguin_id: int, toy_id: int) -> bool:
        """Grant a toy / redemption book into the bag. Returns False if already owned."""
        if toy_id < 1:
            raise ToyError(f"invalid toy {toy_id}", wire=WireError.ITEM_NOT_FOUND)
        return await self.store.add(penguin_id, toy_id)

    async def remove_from_bag(self, penguin_id: int, toy_id: int) -> bool:
        return await self.store.remove(penguin_id, toy_id)

    async def owns(
        self,
        penguin_id: int,
        toy_id: int,
        *,
        clothing_inventory: Sequence[int] | set[int] | None = None,
    ) -> bool:
        if await self.store.owns(penguin_id, toy_id):
            return True
        return bool(clothing_inventory is not None and toy_id in clothing_inventory)

    async def open_toy(
        self,
        penguin_id: int,
        toy_id: int,
        *,
        clothing_inventory: Sequence[int] | set[int] | None = None,
    ) -> int:
        """Validate ownership and return the toy id to open.

        Raises :class:`ToyError` when the toy is missing from bag and clothing.
        """
        if toy_id < 1:
            raise ToyError(f"invalid toy {toy_id}", wire=WireError.ITEM_NOT_FOUND)
        if not await self.owns(
            penguin_id,
            toy_id,
            clothing_inventory=clothing_inventory,
        ):
            raise ToyError(
                f"toy {toy_id} not in bag",
                wire=WireError.ITEM_NOT_FOUND,
            )
        return toy_id


__all__ = [
    "MemoryToyStore",
    "OwnedToyRow",
    "PostgresToyStore",
    "ToyError",
    "ToyService",
    "ToyStore",
]
