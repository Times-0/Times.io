"""Separate matchmaking cluster stubs (deferred; typed ports + memory).

MVP keeps :class:`~timesio.domain.match.MatchService` **in-world** for waddle /
table XT. This module freezes the boundary for a later **extracted matchmaking
cluster** (cross-world lobbies, horizontal match load) without Kafka/NATS —
only a thin in-process pub/sub port that a Redis or bus adapter can replace.
"""

from __future__ import annotations

import contextlib
from collections import defaultdict, deque
from dataclasses import dataclass, field
from typing import Protocol
from uuid import uuid4

from pydantic import BaseModel, ConfigDict, Field

from timesio.domain.match import Match, MatchService, WaddleDefinition
from timesio.enums import (
    MatchKind,
    MatchmakingBusTopic,
    MatchmakingEventKind,
    MatchmakingTicketStatus,
)
from timesio.errors import DomainError


class MatchmakingError(DomainError):
    """Matchmaking-cluster domain failure (stubs never talk to a real cluster)."""


class MatchmakingEnqueueRequest(BaseModel):
    """Boundary DTO to enqueue a seeker into the deferred cluster queue."""

    model_config = ConfigDict(frozen=True)

    penguin_id: int = Field(ge=1)
    world_id: str = Field(min_length=1, max_length=64)
    kind: MatchKind = MatchKind.WADDLE
    rules_key: str = Field(default="stub", min_length=1, max_length=64)
    seat_count: int = Field(default=2, ge=2, le=8)
    preferred_waddle_id: int | None = Field(default=None, ge=1)
    room_ext_id: int | None = Field(default=None, ge=1)
    arena_ext_id: int | None = Field(default=None, ge=1)


class MatchmakingTicket(BaseModel):
    """Queued seeker ticket owned by the matchmaking cluster."""

    model_config = ConfigDict(frozen=True)

    ticket_id: str = Field(min_length=1, max_length=64)
    penguin_id: int = Field(ge=1)
    world_id: str = Field(min_length=1, max_length=64)
    kind: MatchKind
    rules_key: str
    seat_count: int = Field(ge=2, le=8)
    preferred_waddle_id: int | None = Field(default=None, ge=1)
    room_ext_id: int | None = Field(default=None, ge=1)
    arena_ext_id: int | None = Field(default=None, ge=1)
    status: MatchmakingTicketStatus = MatchmakingTicketStatus.QUEUED


class MatchPartyMember(BaseModel):
    """One seat in a formed matchmaking party."""

    model_config = ConfigDict(frozen=True)

    penguin_id: int = Field(ge=1)
    world_id: str = Field(min_length=1, max_length=64)
    ticket_id: str = Field(min_length=1, max_length=64)
    seat_index: int = Field(ge=0)


class MatchAssignment(BaseModel):
    """Cluster → world handoff: which host runs the match and who sits where."""

    model_config = ConfigDict(frozen=True)

    assignment_id: str = Field(min_length=1, max_length=64)
    host_world_id: str = Field(min_length=1, max_length=64)
    kind: MatchKind
    rules_key: str
    waddle_id: int = Field(ge=1)
    room_ext_id: int = Field(ge=1)
    arena_ext_id: int | None = Field(default=None, ge=1)
    seat_count: int = Field(ge=2, le=8)
    members: tuple[MatchPartyMember, ...] = Field(min_length=2)


class MatchmakingEvent(BaseModel):
    """Outbound cluster event (tests / future Redis or bus fan-out)."""

    model_config = ConfigDict(frozen=True)

    kind: MatchmakingEventKind
    ticket: MatchmakingTicket | None = None
    assignment: MatchAssignment | None = None
    topic: MatchmakingBusTopic = MatchmakingBusTopic.TICKETS


class MatchmakingBusMessage(BaseModel):
    """Thin pub/sub envelope — swap Memory → Redis without changing callers."""

    model_config = ConfigDict(frozen=True)

    topic: MatchmakingBusTopic
    event: MatchmakingEvent


class MatchmakingCluster(Protocol):
    """Port for the deferred matchmaking cluster (no live network)."""

    async def enqueue(self, request: MatchmakingEnqueueRequest) -> MatchmakingTicket: ...

    async def cancel(self, ticket_id: str) -> MatchmakingTicket | None: ...

    async def get_ticket(self, ticket_id: str) -> MatchmakingTicket | None: ...

    async def ticket_for_penguin(self, penguin_id: int) -> MatchmakingTicket | None: ...

    async def list_queued(
        self,
        *,
        kind: MatchKind | None = None,
        rules_key: str | None = None,
    ) -> list[MatchmakingTicket]: ...

    async def try_form_matches(self, *, limit: int = 32) -> list[MatchAssignment]: ...

    async def drain_events(self) -> list[MatchmakingEvent]: ...


class MatchmakingBusPort(Protocol):
    """Thin matchmaking pub/sub — not a durable Kafka/NATS bus."""

    async def publish(self, message: MatchmakingBusMessage) -> None: ...

    async def drain(
        self,
        topic: MatchmakingBusTopic | None = None,
    ) -> list[MatchmakingBusMessage]: ...


def _queue_key(kind: MatchKind, rules_key: str, seat_count: int) -> tuple[str, str, int]:
    return (kind.value, rules_key, seat_count)


def _new_ticket_id() -> str:
    return f"mmt-{uuid4().hex[:16]}"


def _new_assignment_id() -> str:
    return f"mma-{uuid4().hex[:16]}"


@dataclass
class MemoryMatchmakingBus:
    """Process-local matchmaking pub/sub (swap later for Redis channels)."""

    messages: list[MatchmakingBusMessage] = field(default_factory=list)

    async def publish(self, message: MatchmakingBusMessage) -> None:
        self.messages.append(message)

    async def drain(self, topic: MatchmakingBusTopic | None = None) -> list[MatchmakingBusMessage]:
        if topic is None:
            drained = list(self.messages)
            self.messages.clear()
            return drained
        kept: list[MatchmakingBusMessage] = []
        selected: list[MatchmakingBusMessage] = []
        for message in self.messages:
            if message.topic is topic:
                selected.append(message)
            else:
                kept.append(message)
        self.messages = kept
        return selected


@dataclass
class MemoryMatchmaker:
    """In-memory FIFO matchmaker — later replace with a real cluster client.

    Matching is keyed by ``(kind, rules_key, seat_count)``. The first queued
    ticket's preferred waddle / room / arena stamps the formed assignment.
    Host world is the first member's ``world_id`` (cross-world seekers join
    that host later via jump / confirm — out of scope for stubs).
    """

    tickets: dict[str, MatchmakingTicket] = field(default_factory=dict)
    by_penguin: dict[int, str] = field(default_factory=dict)
    queues: dict[tuple[str, str, int], deque[str]] = field(
        default_factory=lambda: defaultdict(deque)
    )
    events: list[MatchmakingEvent] = field(default_factory=list)
    next_waddle_id: int = 10_000

    async def enqueue(self, request: MatchmakingEnqueueRequest) -> MatchmakingTicket:
        existing_id = self.by_penguin.get(request.penguin_id)
        if existing_id is not None:
            existing = self.tickets.get(existing_id)
            if existing is not None and existing.status is MatchmakingTicketStatus.QUEUED:
                raise MatchmakingError("penguin already queued for matchmaking")

        ticket = MatchmakingTicket(
            ticket_id=_new_ticket_id(),
            penguin_id=request.penguin_id,
            world_id=request.world_id,
            kind=request.kind,
            rules_key=request.rules_key,
            seat_count=request.seat_count,
            preferred_waddle_id=request.preferred_waddle_id,
            room_ext_id=request.room_ext_id,
            arena_ext_id=request.arena_ext_id,
            status=MatchmakingTicketStatus.QUEUED,
        )
        self.tickets[ticket.ticket_id] = ticket
        self.by_penguin[request.penguin_id] = ticket.ticket_id
        self.queues[_queue_key(ticket.kind, ticket.rules_key, ticket.seat_count)].append(
            ticket.ticket_id
        )
        self.events.append(
            MatchmakingEvent(
                kind=MatchmakingEventKind.TICKET_ENQUEUED,
                ticket=ticket,
                topic=MatchmakingBusTopic.TICKETS,
            )
        )
        return ticket

    async def cancel(self, ticket_id: str) -> MatchmakingTicket | None:
        ticket = self.tickets.get(ticket_id)
        if ticket is None or ticket.status is not MatchmakingTicketStatus.QUEUED:
            return None
        cancelled = ticket.model_copy(update={"status": MatchmakingTicketStatus.CANCELLED})
        self.tickets[ticket_id] = cancelled
        self.by_penguin.pop(ticket.penguin_id, None)
        key = _queue_key(ticket.kind, ticket.rules_key, ticket.seat_count)
        queue = self.queues.get(key)
        if queue is not None:
            with contextlib.suppress(ValueError):
                queue.remove(ticket_id)
        self.events.append(
            MatchmakingEvent(
                kind=MatchmakingEventKind.TICKET_CANCELLED,
                ticket=cancelled,
                topic=MatchmakingBusTopic.TICKETS,
            )
        )
        return cancelled

    async def get_ticket(self, ticket_id: str) -> MatchmakingTicket | None:
        return self.tickets.get(ticket_id)

    async def ticket_for_penguin(self, penguin_id: int) -> MatchmakingTicket | None:
        ticket_id = self.by_penguin.get(penguin_id)
        if ticket_id is None:
            return None
        return self.tickets.get(ticket_id)

    async def list_queued(
        self,
        *,
        kind: MatchKind | None = None,
        rules_key: str | None = None,
    ) -> list[MatchmakingTicket]:
        rows: list[MatchmakingTicket] = []
        for ticket in self.tickets.values():
            if ticket.status is not MatchmakingTicketStatus.QUEUED:
                continue
            if kind is not None and ticket.kind is not kind:
                continue
            if rules_key is not None and ticket.rules_key != rules_key:
                continue
            rows.append(ticket)
        rows.sort(key=lambda row: (row.kind.value, row.rules_key, row.ticket_id))
        return rows

    async def try_form_matches(self, *, limit: int = 32) -> list[MatchAssignment]:
        if limit < 1:
            return []
        formed: list[MatchAssignment] = []
        for key, queue in list(self.queues.items()):
            while len(formed) < limit and len(queue) >= key[2]:
                batch_ids = [queue.popleft() for _ in range(key[2])]
                batch = [self.tickets[ticket_id] for ticket_id in batch_ids]
                assignment = self._assignment_from_batch(batch)
                for ticket in batch:
                    matched = ticket.model_copy(update={"status": MatchmakingTicketStatus.MATCHED})
                    self.tickets[ticket.ticket_id] = matched
                    self.by_penguin.pop(ticket.penguin_id, None)
                self.events.append(
                    MatchmakingEvent(
                        kind=MatchmakingEventKind.MATCH_FORMED,
                        assignment=assignment,
                        topic=MatchmakingBusTopic.ASSIGNMENTS,
                    )
                )
                formed.append(assignment)
        return formed

    def _assignment_from_batch(self, batch: list[MatchmakingTicket]) -> MatchAssignment:
        lead = batch[0]
        waddle_id = lead.preferred_waddle_id
        if waddle_id is None:
            waddle_id = self.next_waddle_id
            self.next_waddle_id += 1
        room_ext_id = lead.room_ext_id if lead.room_ext_id is not None else 100
        members = tuple(
            MatchPartyMember(
                penguin_id=ticket.penguin_id,
                world_id=ticket.world_id,
                ticket_id=ticket.ticket_id,
                seat_index=index,
            )
            for index, ticket in enumerate(batch)
        )
        return MatchAssignment(
            assignment_id=_new_assignment_id(),
            host_world_id=lead.world_id,
            kind=lead.kind,
            rules_key=lead.rules_key,
            waddle_id=waddle_id,
            room_ext_id=room_ext_id,
            arena_ext_id=lead.arena_ext_id,
            seat_count=lead.seat_count,
            members=members,
        )

    async def drain_events(self) -> list[MatchmakingEvent]:
        drained = list(self.events)
        self.events.clear()
        return drained


@dataclass
class MatchmakingBridge:
    """Façade: cluster + thin bus + optional local :class:`MatchService`.

    XT waddle handlers keep talking to ``MatchService``. Call this bridge when
    enqueueing cross-world seekers or applying cluster assignments onto the
    in-world match engine (host world only for stubs).
    """

    cluster: MatchmakingCluster = field(default_factory=MemoryMatchmaker)
    bus: MatchmakingBusPort = field(default_factory=MemoryMatchmakingBus)
    matches: MatchService | None = None
    world_id: str = "1"
    pending: dict[str, MatchAssignment] = field(default_factory=dict)

    def bind_matches(self, matches: MatchService | None) -> None:
        """Rebind the in-world MatchService (WorldEngine wiring / tests)."""
        self.matches = matches

    def bind_world(self, world_id: str) -> None:
        self.world_id = world_id

    async def enqueue(self, request: MatchmakingEnqueueRequest) -> MatchmakingTicket:
        ticket = await self.cluster.enqueue(request)
        event = MatchmakingEvent(
            kind=MatchmakingEventKind.TICKET_ENQUEUED,
            ticket=ticket,
            topic=MatchmakingBusTopic.TICKETS,
        )
        await self.bus.publish(MatchmakingBusMessage(topic=event.topic, event=event))
        return ticket

    async def enqueue_local(
        self,
        penguin_id: int,
        *,
        kind: MatchKind = MatchKind.WADDLE,
        rules_key: str = "stub",
        seat_count: int = 2,
        preferred_waddle_id: int | None = None,
        room_ext_id: int | None = None,
        arena_ext_id: int | None = None,
    ) -> MatchmakingTicket:
        """Enqueue a seeker attributed to this world engine's ``world_id``."""
        return await self.enqueue(
            MatchmakingEnqueueRequest(
                penguin_id=penguin_id,
                world_id=self.world_id,
                kind=kind,
                rules_key=rules_key,
                seat_count=seat_count,
                preferred_waddle_id=preferred_waddle_id,
                room_ext_id=room_ext_id,
                arena_ext_id=arena_ext_id,
            )
        )

    async def cancel(self, ticket_id: str) -> MatchmakingTicket | None:
        cancelled = await self.cluster.cancel(ticket_id)
        if cancelled is None:
            return None
        event = MatchmakingEvent(
            kind=MatchmakingEventKind.TICKET_CANCELLED,
            ticket=cancelled,
            topic=MatchmakingBusTopic.TICKETS,
        )
        await self.bus.publish(MatchmakingBusMessage(topic=event.topic, event=event))
        return cancelled

    async def form_and_publish(self, *, limit: int = 32) -> list[MatchAssignment]:
        """Form parties in the cluster and publish assignments on the thin bus."""
        assignments = await self.cluster.try_form_matches(limit=limit)
        for assignment in assignments:
            self.pending[assignment.assignment_id] = assignment
            event = MatchmakingEvent(
                kind=MatchmakingEventKind.ASSIGNMENT_PUBLISHED,
                assignment=assignment,
                topic=MatchmakingBusTopic.ASSIGNMENTS,
            )
            await self.bus.publish(MatchmakingBusMessage(topic=event.topic, event=event))
        return assignments

    async def apply_assignment(self, assignment: MatchAssignment) -> Match | None:
        """Ensure the host world's MatchService has a lobby for ``assignment``.

        Does **not** seat players (sessions may live on other worlds). Returns
        the registered/fresh :class:`Match` when this bridge's ``world_id`` is
        the host; otherwise ``None``.
        """
        if assignment.host_world_id != self.world_id:
            return None
        if self.matches is None:
            raise MatchmakingError("no MatchService bound for host assignment")

        existing = self.matches.get(assignment.waddle_id)
        if existing is not None:
            self.pending[assignment.assignment_id] = assignment
            return existing

        definition = WaddleDefinition(
            waddle_id=assignment.waddle_id,
            room_ext_id=assignment.room_ext_id,
            seat_count=assignment.seat_count,
            kind=assignment.kind,
            arena_ext_id=assignment.arena_ext_id,
            rules_key=assignment.rules_key,
        )
        match = self.matches.register(definition)
        self.pending[assignment.assignment_id] = assignment
        return match

    async def apply_pending_for_host(self) -> list[Match]:
        """Apply all pending assignments that target this world."""
        applied: list[Match] = []
        for assignment in list(self.pending.values()):
            match = await self.apply_assignment(assignment)
            if match is not None:
                applied.append(match)
        return applied

    def local_lobby_snapshot(self) -> list[dict[str, object]]:
        """Project in-world MatchService lobbies (debug / future cluster sync)."""
        if self.matches is None:
            return []
        return [
            {
                "waddle_id": match.definition.waddle_id,
                "phase": match.phase.value,
                "kind": match.definition.kind.value,
                "seats": match.seat_tokens(),
                "room_ext_id": match.definition.room_ext_id,
            }
            for match in self.matches.iter_matches()
        ]

    def pending_for_penguin(self, penguin_id: int) -> MatchAssignment | None:
        for assignment in self.pending.values():
            if any(member.penguin_id == penguin_id for member in assignment.members):
                return assignment
        return None

    async def drain_bus(
        self,
        topic: MatchmakingBusTopic | None = None,
    ) -> list[MatchmakingBusMessage]:
        return await self.bus.drain(topic)


__all__ = [
    "MatchAssignment",
    "MatchPartyMember",
    "MatchmakingBridge",
    "MatchmakingBusMessage",
    "MatchmakingBusPort",
    "MatchmakingCluster",
    "MatchmakingEnqueueRequest",
    "MatchmakingError",
    "MatchmakingEvent",
    "MatchmakingTicket",
    "MemoryMatchmaker",
    "MemoryMatchmakingBus",
]
