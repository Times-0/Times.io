"""Kafka / NATS-style event bus stubs (deferred; typed ports + memory).

MVP sync stays on Redis pub/sub + Postgres NOTIFY (:class:`~timesio.sync.SyncDispatcher`).
This module freezes a **durable-bus-shaped** boundary for later multi-world fan-out
or an ops event log — without Kafka/NATS clients, brokers, or credentials.
"""

from __future__ import annotations

import contextlib
from collections.abc import Awaitable, Callable, Collection, Mapping
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any, Protocol
from uuid import uuid4

from pydantic import BaseModel, ConfigDict, Field, field_validator

from timesio.domain.matchmaking import MatchmakingBusMessage, MatchmakingEvent
from timesio.enums import EventBusBackend, EventBusTopic, MatchmakingBusTopic
from timesio.errors import DomainError

EventHandler = Callable[["EventEnvelope"], Awaitable[None]]

MATCHMAKING_EVENT_SCHEMA = "matchmaking.event.v1"
SYNC_INVALIDATE_SCHEMA = "sync.invalidate.v1"

_MATCHMAKING_TOPICS: frozenset[EventBusTopic] = frozenset(
    {
        EventBusTopic.MATCHMAKING_TICKETS,
        EventBusTopic.MATCHMAKING_ASSIGNMENTS,
    }
)


class EventBusError(DomainError):
    """Event-bus domain failure (stubs never talk to a live broker)."""


class EventEnvelope(BaseModel):
    """Kafka/NATS-shaped message envelope at the application boundary."""

    model_config = ConfigDict(frozen=True)

    event_id: str = Field(min_length=1, max_length=64)
    topic: EventBusTopic
    key: str | None = Field(default=None, max_length=256)
    payload: dict[str, Any] = Field(default_factory=dict)
    headers: dict[str, str] = Field(default_factory=dict)
    occurred_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    schema_name: str | None = Field(default=None, max_length=128)
    backend_hint: EventBusBackend = EventBusBackend.MEMORY

    @field_validator("occurred_at")
    @classmethod
    def _require_aware(cls, value: datetime) -> datetime:
        if value.tzinfo is None:
            return value.replace(tzinfo=UTC)
        return value.astimezone(UTC)


class EventSubscription(Protocol):
    """Handle returned from :meth:`EventBusPort.subscribe`."""

    @property
    def topic(self) -> EventBusTopic: ...

    @property
    def cancelled(self) -> bool: ...

    async def cancel(self) -> None: ...


class EventBusPort(Protocol):
    """Port for a deferred Kafka/NATS-style bus (no live network)."""

    @property
    def backend(self) -> EventBusBackend: ...

    async def publish(self, envelope: EventEnvelope) -> None: ...

    async def subscribe(self, topic: EventBusTopic, handler: EventHandler) -> EventSubscription: ...

    async def drain(
        self,
        topic: EventBusTopic | None = None,
        *,
        only: Collection[EventBusTopic] | None = None,
    ) -> list[EventEnvelope]: ...


def new_event_id() -> str:
    return f"evt-{uuid4().hex[:16]}"


def make_envelope(
    topic: EventBusTopic,
    payload: Mapping[str, Any] | None = None,
    *,
    key: str | None = None,
    headers: Mapping[str, str] | None = None,
    schema_name: str | None = None,
    event_id: str | None = None,
    occurred_at: datetime | None = None,
    backend_hint: EventBusBackend = EventBusBackend.MEMORY,
) -> EventEnvelope:
    """Build a frozen :class:`EventEnvelope` with generated id / timestamp."""
    return EventEnvelope(
        event_id=event_id or new_event_id(),
        topic=topic,
        key=key,
        payload=dict(payload or {}),
        headers=dict(headers or {}),
        occurred_at=occurred_at or datetime.now(UTC),
        schema_name=schema_name,
        backend_hint=backend_hint,
    )


def event_bus_topic_for_matchmaking(topic: MatchmakingBusTopic) -> EventBusTopic:
    """Map thin matchmaking topics onto the deferred bus topic enum."""
    if topic is MatchmakingBusTopic.TICKETS:
        return EventBusTopic.MATCHMAKING_TICKETS
    if topic is MatchmakingBusTopic.ASSIGNMENTS:
        return EventBusTopic.MATCHMAKING_ASSIGNMENTS
    raise EventBusError(f"unsupported matchmaking bus topic: {topic!r}")


def matchmaking_topic_for_event_bus(topic: EventBusTopic) -> MatchmakingBusTopic:
    """Inverse of :func:`event_bus_topic_for_matchmaking`."""
    if topic is EventBusTopic.MATCHMAKING_TICKETS:
        return MatchmakingBusTopic.TICKETS
    if topic is EventBusTopic.MATCHMAKING_ASSIGNMENTS:
        return MatchmakingBusTopic.ASSIGNMENTS
    raise EventBusError(f"event bus topic is not a matchmaking topic: {topic!r}")


@dataclass(slots=True)
class _MemorySubscription:
    topic: EventBusTopic
    handler: EventHandler
    _bus: MemoryEventBus
    cancelled: bool = False

    async def cancel(self) -> None:
        if self.cancelled:
            return
        self.cancelled = True
        self._bus._drop_subscription(self)


@dataclass
class MemoryEventBus:
    """Process-local Kafka/NATS-shaped bus — swap later for a real client.

    Publishes append to an in-process log (drainable in tests) and fan out to
    active topic subscribers. No durability, no credentials, no broker I/O.
    """

    backend: EventBusBackend = field(default=EventBusBackend.MEMORY, init=False)
    messages: list[EventEnvelope] = field(default_factory=list)
    _subscriptions: list[_MemorySubscription] = field(default_factory=list, repr=False)

    async def publish(self, envelope: EventEnvelope) -> None:
        if envelope.backend_hint is not EventBusBackend.MEMORY:
            raise EventBusError(
                f"MemoryEventBus refuses non-memory backend_hint={envelope.backend_hint!r}"
            )
        self.messages.append(envelope)
        for sub in list(self._subscriptions):
            if not sub.cancelled and sub.topic is envelope.topic:
                await sub.handler(envelope)

    async def subscribe(self, topic: EventBusTopic, handler: EventHandler) -> EventSubscription:
        sub = _MemorySubscription(topic=topic, handler=handler, _bus=self)
        self._subscriptions.append(sub)
        return sub

    def _drop_subscription(self, sub: _MemorySubscription) -> None:
        with contextlib.suppress(ValueError):
            self._subscriptions.remove(sub)

    async def drain(
        self,
        topic: EventBusTopic | None = None,
        *,
        only: Collection[EventBusTopic] | None = None,
    ) -> list[EventEnvelope]:
        if topic is not None and only is not None:
            raise EventBusError("pass topic or only=, not both")
        if topic is None and only is None:
            drained = list(self.messages)
            self.messages.clear()
            return drained

        wanted: Collection[EventBusTopic]
        if topic is not None:
            wanted = (topic,)
        else:
            assert only is not None
            wanted = only

        kept: list[EventEnvelope] = []
        selected: list[EventEnvelope] = []
        for message in self.messages:
            if message.topic in wanted:
                selected.append(message)
            else:
                kept.append(message)
        self.messages = kept
        return selected

    @property
    def active_subscription_count(self) -> int:
        return sum(1 for sub in self._subscriptions if not sub.cancelled)


@dataclass
class EventBusMatchmakingAdapter:
    """Thin :class:`~timesio.domain.matchmaking.MatchmakingBusPort` over :class:`EventBusPort`.

    Lets matchmaking keep its typed envelopes while routing through the
    deferred Kafka/NATS-shaped bus (in-memory today). Shared buses keep
    non-matchmaking envelopes when draining.
    """

    bus: EventBusPort
    source: str = "timesio.matchmaking"

    async def publish(self, message: MatchmakingBusMessage) -> None:
        topic = event_bus_topic_for_matchmaking(message.topic)
        envelope = make_envelope(
            topic,
            message.event.model_dump(mode="json"),
            key=_matchmaking_partition_key(message.event),
            headers={
                "schema": MATCHMAKING_EVENT_SCHEMA,
                "source": self.source,
                "matchmaking_topic": message.topic.value,
            },
            schema_name=MATCHMAKING_EVENT_SCHEMA,
        )
        await self.bus.publish(envelope)

    async def drain(
        self,
        topic: MatchmakingBusTopic | None = None,
    ) -> list[MatchmakingBusMessage]:
        if topic is None:
            envelopes = await self.bus.drain(only=_MATCHMAKING_TOPICS)
        else:
            envelopes = await self.bus.drain(event_bus_topic_for_matchmaking(topic))
        out: list[MatchmakingBusMessage] = []
        for envelope in envelopes:
            event = MatchmakingEvent.model_validate(envelope.payload)
            mm_topic = matchmaking_topic_for_event_bus(envelope.topic)
            out.append(MatchmakingBusMessage(topic=mm_topic, event=event))
        return out


def _matchmaking_partition_key(event: MatchmakingEvent) -> str | None:
    if event.ticket is not None:
        return f"ticket:{event.ticket.ticket_id}"
    if event.assignment is not None:
        return f"assignment:{event.assignment.assignment_id}"
    return None


__all__ = [
    "MATCHMAKING_EVENT_SCHEMA",
    "SYNC_INVALIDATE_SCHEMA",
    "EventBusError",
    "EventBusMatchmakingAdapter",
    "EventBusPort",
    "EventEnvelope",
    "EventHandler",
    "EventSubscription",
    "MemoryEventBus",
    "event_bus_topic_for_matchmaking",
    "make_envelope",
    "matchmaking_topic_for_event_bus",
    "new_event_id",
]
