"""Card-Jitsu / Sensei entry domain: ninja ranks, elemental levels, cards."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Protocol

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert as pg_insert

from timesio.errors import DomainError, WireError
from timesio.infra.models.ninja import NinjaCardOwnership, NinjaProgress
from timesio.infra.postgres import PostgresPort

# Wire third-token ceilings from public CP / Houdini Sensei entry contracts.
NINJA_BELT_LEVELS = 10
FIRE_LEVELS = 5
WATER_LEVELS = 5
SNOW_LEVELS = 24


class NinjaError(DomainError):
    """Ninja-progress domain failure with an optional wire mapping."""

    def __init__(self, message: str, *, wire: WireError | None = None) -> None:
        self.wire = wire
        super().__init__(message)


@dataclass(frozen=True, slots=True)
class NinjaCard:
    """One owned Card-Jitsu card stack."""

    card_id: int
    quantity: int


@dataclass(frozen=True, slots=True)
class NinjaProgressState:
    """Durable Sensei-entry progress snapshot for one penguin."""

    penguin_id: int
    rank: int = 0
    progress: int = 0
    fire_rank: int = 0
    fire_progress: int = 0
    water_rank: int = 0
    water_progress: int = 0
    snow_rank: int = 0
    snow_progress: int = 0


def _default_progress(penguin_id: int) -> NinjaProgressState:
    return NinjaProgressState(penguin_id=penguin_id)


def _clamp_percent(value: int) -> int:
    return max(0, min(100, int(value)))


def card_row_string(card: NinjaCard) -> str:
    """Wire token ``card_id,quantity`` for ``gcd`` payloads."""
    return f"{card.card_id},{card.quantity}"


def cards_payload(cards: list[NinjaCard]) -> str:
    """Join owned cards as ``id,qty|id,qty|…`` (empty when none)."""
    return "|".join(card_row_string(card) for card in cards)


class NinjaStore(Protocol):
    """Persistence port for ninja progress + card bag (Postgres SoR)."""

    async def get_progress(self, penguin_id: int) -> NinjaProgressState: ...

    async def save_progress(self, state: NinjaProgressState) -> NinjaProgressState: ...

    async def list_cards(self, penguin_id: int) -> list[NinjaCard]: ...

    async def set_card(
        self,
        penguin_id: int,
        card_id: int,
        quantity: int,
    ) -> NinjaCard: ...


@dataclass
class MemoryNinjaStore:
    """Process-local ninja progress + cards for unit tests and stubs."""

    progress: dict[int, NinjaProgressState] = field(default_factory=dict)
    cards: dict[tuple[int, int], int] = field(default_factory=dict)

    async def get_progress(self, penguin_id: int) -> NinjaProgressState:
        return self.progress.get(penguin_id) or _default_progress(penguin_id)

    async def save_progress(self, state: NinjaProgressState) -> NinjaProgressState:
        self.progress[state.penguin_id] = state
        return state

    async def list_cards(self, penguin_id: int) -> list[NinjaCard]:
        rows = [
            NinjaCard(card_id=card_id, quantity=qty)
            for (owner, card_id), qty in sorted(self.cards.items())
            if owner == penguin_id and qty > 0
        ]
        return rows

    async def set_card(
        self,
        penguin_id: int,
        card_id: int,
        quantity: int,
    ) -> NinjaCard:
        if card_id < 1:
            raise NinjaError("invalid card id", wire=WireError.ITEM_NOT_FOUND)
        if quantity <= 0:
            self.cards.pop((penguin_id, card_id), None)
            return NinjaCard(card_id=card_id, quantity=0)
        self.cards[(penguin_id, card_id)] = quantity
        return NinjaCard(card_id=card_id, quantity=quantity)


@dataclass
class PostgresNinjaStore:
    """Postgres-backed ``ninja_progress`` + ``ninja_cards``."""

    postgres: PostgresPort

    @staticmethod
    def _to_progress(row: NinjaProgress) -> NinjaProgressState:
        return NinjaProgressState(
            penguin_id=int(row.penguin_id),
            rank=int(row.rank),
            progress=int(row.progress),
            fire_rank=int(row.fire_rank),
            fire_progress=int(row.fire_progress),
            water_rank=int(row.water_rank),
            water_progress=int(row.water_progress),
            snow_rank=int(row.snow_rank),
            snow_progress=int(row.snow_progress),
        )

    async def get_progress(self, penguin_id: int) -> NinjaProgressState:
        async with self.postgres.session() as session:
            row = await session.get(NinjaProgress, penguin_id)
        if row is None:
            return _default_progress(penguin_id)
        return self._to_progress(row)

    async def save_progress(self, state: NinjaProgressState) -> NinjaProgressState:
        values = {
            "penguin_id": state.penguin_id,
            "rank": state.rank,
            "progress": state.progress,
            "fire_rank": state.fire_rank,
            "fire_progress": state.fire_progress,
            "water_rank": state.water_rank,
            "water_progress": state.water_progress,
            "snow_rank": state.snow_rank,
            "snow_progress": state.snow_progress,
            "updated_at": datetime.now(UTC),
        }
        stmt = (
            pg_insert(NinjaProgress)
            .values(**values)
            .on_conflict_do_update(
                index_elements=["penguin_id"],
                set_={
                    "rank": state.rank,
                    "progress": state.progress,
                    "fire_rank": state.fire_rank,
                    "fire_progress": state.fire_progress,
                    "water_rank": state.water_rank,
                    "water_progress": state.water_progress,
                    "snow_rank": state.snow_rank,
                    "snow_progress": state.snow_progress,
                    "updated_at": values["updated_at"],
                },
            )
            .returning(NinjaProgress)
        )
        async with self.postgres.session() as session, session.begin():
            row = (await session.scalars(stmt)).one()
        return self._to_progress(row)

    async def list_cards(self, penguin_id: int) -> list[NinjaCard]:
        stmt = (
            select(NinjaCardOwnership)
            .where(NinjaCardOwnership.penguin_id == penguin_id)
            .order_by(NinjaCardOwnership.card_id.asc())
        )
        async with self.postgres.session() as session:
            rows = (await session.scalars(stmt)).all()
        return [
            NinjaCard(card_id=int(row.card_id), quantity=int(row.quantity))
            for row in rows
            if int(row.quantity) > 0
        ]

    async def set_card(
        self,
        penguin_id: int,
        card_id: int,
        quantity: int,
    ) -> NinjaCard:
        if card_id < 1:
            raise NinjaError("invalid card id", wire=WireError.ITEM_NOT_FOUND)
        if quantity <= 0:
            async with self.postgres.session() as session, session.begin():
                row = await session.get(NinjaCardOwnership, (penguin_id, card_id))
                if row is not None:
                    await session.delete(row)
            return NinjaCard(card_id=card_id, quantity=0)
        stmt = (
            pg_insert(NinjaCardOwnership)
            .values(penguin_id=penguin_id, card_id=card_id, quantity=quantity)
            .on_conflict_do_update(
                index_elements=["penguin_id", "card_id"],
                set_={"quantity": quantity},
            )
            .returning(NinjaCardOwnership)
        )
        async with self.postgres.session() as session, session.begin():
            row = (await session.scalars(stmt)).one()
        return NinjaCard(card_id=int(row.card_id), quantity=int(row.quantity))


@dataclass
class NinjaService:
    """Domain façade for Sensei / Card-Jitsu entry XT stubs."""

    store: NinjaStore = field(default_factory=MemoryNinjaStore)

    async def get_progress(self, penguin_id: int) -> NinjaProgressState:
        return await self.store.get_progress(penguin_id)

    async def save_progress(self, state: NinjaProgressState) -> NinjaProgressState:
        return await self.store.save_progress(state)

    async def list_cards(self, penguin_id: int) -> list[NinjaCard]:
        return await self.store.list_cards(penguin_id)

    async def set_card(
        self,
        penguin_id: int,
        card_id: int,
        quantity: int,
    ) -> NinjaCard:
        return await self.store.set_card(penguin_id, card_id, quantity)

    def belt_percent(self, state: NinjaProgressState) -> int:
        """Stub percent-to-next-belt; full XP thresholds land with the game engine."""
        if state.rank >= NINJA_BELT_LEVELS - 1:
            return 0
        return _clamp_percent(state.progress)

    def fire_percent(self, state: NinjaProgressState) -> int:
        if state.fire_rank >= FIRE_LEVELS - 1:
            return 0
        return _clamp_percent(state.fire_progress)

    def water_percent(self, state: NinjaProgressState) -> int:
        if state.water_rank >= WATER_LEVELS - 1:
            return 0
        return _clamp_percent(state.water_progress)


__all__ = [
    "FIRE_LEVELS",
    "NINJA_BELT_LEVELS",
    "NinjaCard",
    "NinjaError",
    "NinjaProgressState",
    "NinjaService",
    "NinjaStore",
    "MemoryNinjaStore",
    "PostgresNinjaStore",
    "SNOW_LEVELS",
    "WATER_LEVELS",
    "card_row_string",
    "cards_payload",
]
