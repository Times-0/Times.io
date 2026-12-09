"""EPF / PSA spy-phone domain: agent status, field ops, medals, COM mail."""

from __future__ import annotations

import random
from collections.abc import Sequence
from dataclasses import dataclass, field
from datetime import UTC, date, datetime, timedelta
from typing import Protocol

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert as pg_insert

from timesio.domain.epf_missions import (
    SPY_DRILL_REWARD_CAP,
    SYSTEM_DEFENDER_REWARD_CAP,
    SpyDrillsOffer,
    clamp_reward_medals,
    offer_spy_drills,
)
from timesio.domain.inventory import InventoryService
from timesio.enums import EpfMedalCheckCode, FieldOpStatus
from timesio.errors import DomainError, WireError
from timesio.infra.models.epf import EpfAgent, EpfComMessage
from timesio.infra.postgres import PostgresPort

FIELD_OP_COMPLETION_MEDALS = 2
COM_MESSAGE_LIMIT = 10


class EpfError(DomainError):
    """EPF / field-ops domain failure with an optional wire mapping."""

    def __init__(self, message: str, *, wire: WireError | None = None) -> None:
        self.wire = wire
        super().__init__(message)


@dataclass(frozen=True, slots=True)
class EpfAgentState:
    """Durable spy-phone agent snapshot for one penguin."""

    penguin_id: int
    is_agent: bool = False
    field_op_status: FieldOpStatus = FieldOpStatus.IDLE
    career_medals: int = 0
    agent_medals: int = 0
    last_field_op: datetime = field(default_factory=lambda: datetime.now(UTC))
    com_message_read_at: datetime = field(default_factory=lambda: datetime.now(UTC))


@dataclass(frozen=True, slots=True)
class EpfComMessageRow:
    """One COM / spy-phone bulletin entry."""

    id: int
    body: str
    character_id: int
    created_at: datetime

    def wire_token(self) -> str:
        """Client message token ``body|unix_ts|character_id``."""
        ts = int(self.created_at.timestamp())
        return f"{self.body}|{ts}|{self.character_id}"


@dataclass(frozen=True, slots=True)
class FieldOpAdvanceResult:
    """Result of advancing weekly field-op progress."""

    state: EpfAgentState
    completed: bool = False


@dataclass(frozen=True, slots=True)
class EpfBuyResult:
    """Result of spending agent medals on an EPF catalog item."""

    item_id: int
    agent_medals: int


class EpfStore(Protocol):
    """Persistence port for agent progress + COM messages (Postgres SoR)."""

    async def get_agent(self, penguin_id: int) -> EpfAgentState: ...

    async def save_agent(self, state: EpfAgentState) -> EpfAgentState: ...

    async def list_com_messages(
        self,
        *,
        limit: int = COM_MESSAGE_LIMIT,
    ) -> list[EpfComMessageRow]: ...

    async def add_com_message(
        self,
        body: str,
        character_id: int,
        *,
        created_at: datetime | None = None,
    ) -> EpfComMessageRow: ...


def _monday_of(day: date) -> date:
    return day - timedelta(days=day.weekday())


def _ensure_aware(value: datetime) -> datetime:
    if value.tzinfo is None:
        return value.replace(tzinfo=UTC)
    return value


def _default_agent(penguin_id: int) -> EpfAgentState:
    now = datetime.now(UTC)
    return EpfAgentState(
        penguin_id=penguin_id,
        last_field_op=now,
        com_message_read_at=now,
    )


@dataclass
class MemoryEpfStore:
    """Process-local EPF agent + COM store for unit tests."""

    agents: dict[int, EpfAgentState] = field(default_factory=dict)
    messages: list[EpfComMessageRow] = field(default_factory=list)
    _next_message_id: int = 1

    async def get_agent(self, penguin_id: int) -> EpfAgentState:
        return self.agents.get(penguin_id) or _default_agent(penguin_id)

    async def save_agent(self, state: EpfAgentState) -> EpfAgentState:
        self.agents[state.penguin_id] = state
        return state

    async def list_com_messages(self, *, limit: int = COM_MESSAGE_LIMIT) -> list[EpfComMessageRow]:
        rows = sorted(self.messages, key=lambda row: row.created_at, reverse=True)
        return rows[:limit]

    async def add_com_message(
        self,
        body: str,
        character_id: int,
        *,
        created_at: datetime | None = None,
    ) -> EpfComMessageRow:
        row = EpfComMessageRow(
            id=self._next_message_id,
            body=body,
            character_id=character_id,
            created_at=_ensure_aware(created_at or datetime.now(UTC)),
        )
        self._next_message_id += 1
        self.messages.append(row)
        return row


@dataclass
class PostgresEpfStore:
    """Postgres-backed ``epf_agents`` + ``epf_com_messages``."""

    postgres: PostgresPort

    @staticmethod
    def _to_agent(row: EpfAgent) -> EpfAgentState:
        return EpfAgentState(
            penguin_id=int(row.penguin_id),
            is_agent=bool(row.is_agent),
            field_op_status=FieldOpStatus(int(row.field_op_status)),
            career_medals=int(row.career_medals),
            agent_medals=int(row.agent_medals),
            last_field_op=_ensure_aware(row.last_field_op),
            com_message_read_at=_ensure_aware(row.com_message_read_at),
        )

    @staticmethod
    def _to_message(row: EpfComMessage) -> EpfComMessageRow:
        return EpfComMessageRow(
            id=int(row.id),
            body=str(row.body),
            character_id=int(row.character_id),
            created_at=_ensure_aware(row.created_at),
        )

    async def get_agent(self, penguin_id: int) -> EpfAgentState:
        async with self.postgres.session() as session:
            row = await session.get(EpfAgent, penguin_id)
        if row is None:
            return _default_agent(penguin_id)
        return self._to_agent(row)

    async def save_agent(self, state: EpfAgentState) -> EpfAgentState:
        values = {
            "penguin_id": state.penguin_id,
            "is_agent": state.is_agent,
            "field_op_status": int(state.field_op_status),
            "career_medals": state.career_medals,
            "agent_medals": state.agent_medals,
            "last_field_op": state.last_field_op,
            "com_message_read_at": state.com_message_read_at,
        }
        stmt = (
            pg_insert(EpfAgent)
            .values(**values)
            .on_conflict_do_update(
                index_elements=["penguin_id"],
                set_={
                    "is_agent": state.is_agent,
                    "field_op_status": int(state.field_op_status),
                    "career_medals": state.career_medals,
                    "agent_medals": state.agent_medals,
                    "last_field_op": state.last_field_op,
                    "com_message_read_at": state.com_message_read_at,
                },
            )
            .returning(EpfAgent)
        )
        async with self.postgres.session() as session, session.begin():
            row = (await session.scalars(stmt)).one()
        return self._to_agent(row)

    async def list_com_messages(self, *, limit: int = COM_MESSAGE_LIMIT) -> list[EpfComMessageRow]:
        stmt = (
            select(EpfComMessage)
            .order_by(EpfComMessage.created_at.desc())
            .limit(limit)
        )
        async with self.postgres.session() as session:
            rows = (await session.scalars(stmt)).all()
        return [self._to_message(row) for row in rows]

    async def add_com_message(
        self,
        body: str,
        character_id: int,
        *,
        created_at: datetime | None = None,
    ) -> EpfComMessageRow:
        when = _ensure_aware(created_at or datetime.now(UTC))
        async with self.postgres.session() as session, session.begin():
            row = EpfComMessage(body=body, character_id=character_id, created_at=when)
            session.add(row)
            await session.flush()
            return self._to_message(row)


@dataclass
class EpfService:
    """Domain façade for spy-phone / field-ops / medal shop."""

    store: EpfStore = field(default_factory=MemoryEpfStore)
    inventory: InventoryService | None = None

    def bind_inventory(self, inventory: InventoryService) -> None:
        self.inventory = inventory

    async def get_agent(self, penguin_id: int) -> EpfAgentState:
        return await self.store.get_agent(penguin_id)

    async def is_agent(self, penguin_id: int) -> bool:
        return (await self.get_agent(penguin_id)).is_agent

    async def activate_agent(self, penguin_id: int) -> EpfAgentState:
        """Become an EPF/PSA agent (idempotent once already active)."""
        state = await self.store.get_agent(penguin_id)
        if state.is_agent:
            return state
        return await self.store.save_agent(
            EpfAgentState(
                penguin_id=penguin_id,
                is_agent=True,
                field_op_status=state.field_op_status,
                career_medals=state.career_medals,
                agent_medals=state.agent_medals,
                last_field_op=state.last_field_op,
                com_message_read_at=state.com_message_read_at,
            )
        )

    async def get_field_op_status(
        self,
        penguin_id: int,
        *,
        today: date | None = None,
    ) -> FieldOpStatus:
        """Return field-op status, resetting to idle when last op is before this Monday."""
        state = await self._maybe_reset_field_op(penguin_id, today=today)
        return state.field_op_status

    async def set_field_op_status(
        self,
        penguin_id: int,
        status: int,
        *,
        today: date | None = None,
        now: datetime | None = None,
    ) -> FieldOpAdvanceResult:
        """Advance field-op by exactly one step (0→1→2); medals on completion."""
        state = await self._maybe_reset_field_op(penguin_id, today=today)
        if not state.is_agent:
            raise EpfError("not an agent", wire=WireError.MISSING_ITEM)
        try:
            requested = FieldOpStatus(status)
        except ValueError as exc:
            raise EpfError(f"invalid field op status {status}") from exc
        next_value = int(state.field_op_status) + 1
        if next_value > int(FieldOpStatus.COMPLETE):
            raise EpfError("field op already complete")
        expected = FieldOpStatus(next_value)
        if requested is not expected:
            raise EpfError(
                f"field op must advance to {int(expected)}, got {status}",
            )
        when = _ensure_aware(now or datetime.now(UTC))
        completed = requested is FieldOpStatus.COMPLETE
        career = state.career_medals + (FIELD_OP_COMPLETION_MEDALS if completed else 0)
        medals = state.agent_medals + (FIELD_OP_COMPLETION_MEDALS if completed else 0)
        updated = await self.store.save_agent(
            EpfAgentState(
                penguin_id=penguin_id,
                is_agent=True,
                field_op_status=requested,
                career_medals=career,
                agent_medals=medals,
                last_field_op=when,
                com_message_read_at=state.com_message_read_at,
            )
        )
        return FieldOpAdvanceResult(state=updated, completed=completed)

    async def get_points(self, penguin_id: int) -> tuple[int, int]:
        state = await self.store.get_agent(penguin_id)
        return state.career_medals, state.agent_medals

    async def grant_medals(
        self,
        penguin_id: int,
        medals: int,
        *,
        cap: int,
    ) -> EpfAgentState:
        """Award career + agent medals (capped); agents only."""
        state = await self.store.get_agent(penguin_id)
        if not state.is_agent:
            raise EpfError("not an agent", wire=WireError.MISSING_ITEM)
        awarded = clamp_reward_medals(medals, cap=cap)
        if awarded == 0:
            return state
        return await self.store.save_agent(
            EpfAgentState(
                penguin_id=penguin_id,
                is_agent=True,
                field_op_status=state.field_op_status,
                career_medals=state.career_medals + awarded,
                agent_medals=state.agent_medals + awarded,
                last_field_op=state.last_field_op,
                com_message_read_at=state.com_message_read_at,
            )
        )

    async def grant_system_defender_reward(
        self,
        penguin_id: int,
        medals: int,
    ) -> EpfAgentState:
        """System Defender medal grant (`f#epfgrantreward`, cap 45)."""
        return await self.grant_medals(
            penguin_id,
            medals,
            cap=SYSTEM_DEFENDER_REWARD_CAP,
        )

    def offer_spy_drills(
        self,
        *,
        rng: random.Random | None = None,
    ) -> SpyDrillsOffer:
        """Spy Drills lobby offer (`z#zr`) — three drill ids + difficulty."""
        return offer_spy_drills(rng=rng)

    async def complete_spy_drill(
        self,
        penguin_id: int,
        medals: int,
    ) -> EpfAgentState:
        """Spy Drills completion medal grant (`z#zc`, cap 6)."""
        return await self.grant_medals(
            penguin_id,
            medals,
            cap=SPY_DRILL_REWARD_CAP,
        )

    async def check_medal_stamp(
        self,
        penguin_id: int,
        stamp_id: int,
        *,
        has_stamp: bool,
    ) -> EpfMedalCheckCode:
        """Medal-stamp gate (`z#epfsf`) — agent + earned-stamp check."""
        del stamp_id
        state = await self.store.get_agent(penguin_id)
        if not state.is_agent:
            return EpfMedalCheckCode.NOT_AN_AGENT
        if not has_stamp:
            return EpfMedalCheckCode.NO_EARNED_MEDAL
        return EpfMedalCheckCode.ALREADY_HAS_MEDAL

    async def buy_item(self, penguin_id: int, item_id: int) -> EpfBuyResult:
        """Spend agent medals on an EPF catalog item and grant ownership."""
        if self.inventory is None:
            raise EpfError("inventory not bound")
        state = await self.store.get_agent(penguin_id)
        if not state.is_agent:
            raise EpfError("not an agent", wire=WireError.MISSING_ITEM)
        crumb = self.inventory.item(item_id)
        if crumb is None or not crumb.is_active or not crumb.is_epf:
            raise EpfError(f"unknown epf item {item_id}", wire=WireError.ITEM_NOT_FOUND)
        if await self.inventory.owns(penguin_id, item_id):
            raise EpfError(f"item {item_id} already owned", wire=WireError.ALREADY_OWNED)
        if state.agent_medals < crumb.cost:
            raise EpfError(
                f"insufficient medals: {state.agent_medals} < {crumb.cost}",
                wire=WireError.INSUFFICIENT_MEDALS,
            )
        added = await self.inventory.store.add_owned(penguin_id, item_id)
        if not added:
            raise EpfError(f"item {item_id} already owned", wire=WireError.ALREADY_OWNED)
        updated = await self.store.save_agent(
            EpfAgentState(
                penguin_id=penguin_id,
                is_agent=True,
                field_op_status=state.field_op_status,
                career_medals=state.career_medals,
                agent_medals=state.agent_medals - crumb.cost,
                last_field_op=state.last_field_op,
                com_message_read_at=state.com_message_read_at,
            )
        )
        return EpfBuyResult(item_id=item_id, agent_medals=updated.agent_medals)

    async def list_com_messages(
        self,
        penguin_id: int,
        *,
        mark_read: bool = True,
        now: datetime | None = None,
    ) -> tuple[bool, list[EpfComMessageRow]]:
        """Return ``(has_unread, messages)`` and optionally advance the read cursor."""
        state = await self.store.get_agent(penguin_id)
        messages = await self.store.list_com_messages()
        has_unread = any(
            _ensure_aware(row.created_at) > _ensure_aware(state.com_message_read_at)
            for row in messages
        )
        if mark_read:
            when = _ensure_aware(now or datetime.now(UTC))
            await self.store.save_agent(
                EpfAgentState(
                    penguin_id=penguin_id,
                    is_agent=state.is_agent,
                    field_op_status=state.field_op_status,
                    career_medals=state.career_medals,
                    agent_medals=state.agent_medals,
                    last_field_op=state.last_field_op,
                    com_message_read_at=when,
                )
            )
        return has_unread, messages

    async def seed_com_messages(self, rows: Sequence[tuple[str, int]]) -> list[EpfComMessageRow]:
        """Test/helper seed: ``(body, character_id)`` pairs."""
        out: list[EpfComMessageRow] = []
        for body, character_id in rows:
            out.append(await self.store.add_com_message(body, character_id))
        return out

    async def _maybe_reset_field_op(
        self,
        penguin_id: int,
        *,
        today: date | None = None,
    ) -> EpfAgentState:
        state = await self.store.get_agent(penguin_id)
        current = today or datetime.now(UTC).date()
        monday = _monday_of(current)
        last = _ensure_aware(state.last_field_op).date()
        if last < monday and state.field_op_status is not FieldOpStatus.IDLE:
            return await self.store.save_agent(
                EpfAgentState(
                    penguin_id=penguin_id,
                    is_agent=state.is_agent,
                    field_op_status=FieldOpStatus.IDLE,
                    career_medals=state.career_medals,
                    agent_medals=state.agent_medals,
                    last_field_op=state.last_field_op,
                    com_message_read_at=state.com_message_read_at,
                )
            )
        return state


__all__ = [
    "COM_MESSAGE_LIMIT",
    "FIELD_OP_COMPLETION_MEDALS",
    "EpfAgentState",
    "EpfBuyResult",
    "EpfComMessageRow",
    "EpfError",
    "EpfService",
    "EpfStore",
    "FieldOpAdvanceResult",
    "MemoryEpfStore",
    "PostgresEpfStore",
    "SPY_DRILL_REWARD_CAP",
    "SYSTEM_DEFENDER_REWARD_CAP",
    "SpyDrillsOffer",
]
