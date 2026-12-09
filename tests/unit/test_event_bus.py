"""Kafka/NATS-style EventBus ports + MemoryEventBus stubs."""

from __future__ import annotations

from datetime import UTC, datetime

import pytest

from timesio.domain.event_bus import (
    SYNC_INVALIDATE_SCHEMA,
    EventBusError,
    EventEnvelope,
    MemoryEventBus,
    make_envelope,
    new_event_id,
)
from timesio.domain.world import WorldEngine
from timesio.enums import EventBusBackend, EventBusTopic


def test_make_envelope_defaults_and_naive_timestamp() -> None:
    envelope = make_envelope(
        EventBusTopic.SYNC_INVALIDATE,
        {"channel": "catalog"},
        key="catalog",
        schema_name=SYNC_INVALIDATE_SCHEMA,
        occurred_at=datetime(2026, 12, 8, 12, 0, 0),  # naive → UTC
    )
    assert envelope.event_id.startswith("evt-")
    assert envelope.topic is EventBusTopic.SYNC_INVALIDATE
    assert envelope.key == "catalog"
    assert envelope.payload == {"channel": "catalog"}
    assert envelope.schema_name == SYNC_INVALIDATE_SCHEMA
    assert envelope.backend_hint is EventBusBackend.MEMORY
    assert envelope.occurred_at.tzinfo is not None
    assert envelope.occurred_at == datetime(2026, 12, 8, 12, 0, 0, tzinfo=UTC)
    assert new_event_id().startswith("evt-")


@pytest.mark.asyncio
async def test_memory_publish_subscribe_and_cancel() -> None:
    bus = MemoryEventBus()
    assert bus.backend is EventBusBackend.MEMORY
    seen: list[str] = []

    async def on_sync(envelope: EventEnvelope) -> None:
        seen.append(str(envelope.payload.get("channel", "")))

    sub = await bus.subscribe(EventBusTopic.SYNC_INVALIDATE, on_sync)
    assert bus.active_subscription_count == 1

    await bus.publish(
        make_envelope(
            EventBusTopic.SYNC_INVALIDATE,
            {"channel": "catalog.items"},
            schema_name=SYNC_INVALIDATE_SCHEMA,
        )
    )
    await bus.publish(make_envelope(EventBusTopic.WORLD_FANOUT, {"world_id": "blizzard"}))
    assert seen == ["catalog.items"]

    await sub.cancel()
    await sub.cancel()  # idempotent
    assert sub.cancelled is True
    assert bus.active_subscription_count == 0

    await bus.publish(make_envelope(EventBusTopic.SYNC_INVALIDATE, {"channel": "after-cancel"}))
    assert seen == ["catalog.items"]


@pytest.mark.asyncio
async def test_memory_drain_topic_and_only() -> None:
    bus = MemoryEventBus()
    await bus.publish(make_envelope(EventBusTopic.SYNC_INVALIDATE, {"n": 1}))
    await bus.publish(make_envelope(EventBusTopic.WORLD_FANOUT, {"n": 2}))
    await bus.publish(make_envelope(EventBusTopic.SYNC_INVALIDATE, {"n": 3}))

    sync_only = await bus.drain(EventBusTopic.SYNC_INVALIDATE)
    assert [row.payload["n"] for row in sync_only] == [1, 3]
    remaining = await bus.drain()
    assert [row.payload["n"] for row in remaining] == [2]
    assert await bus.drain() == []

    await bus.publish(make_envelope(EventBusTopic.SYNC_INVALIDATE, {"n": 4}))
    await bus.publish(make_envelope(EventBusTopic.WORLD_FANOUT, {"n": 5}))
    await bus.publish(make_envelope(EventBusTopic.MATCHMAKING_TICKETS, {"kind": "ticket_enqueued"}))
    selected = await bus.drain(
        only={EventBusTopic.SYNC_INVALIDATE, EventBusTopic.MATCHMAKING_TICKETS}
    )
    assert [row.payload for row in selected] == [
        {"n": 4},
        {"kind": "ticket_enqueued"},
    ]
    left = await bus.drain()
    assert [row.payload["n"] for row in left] == [5]


@pytest.mark.asyncio
async def test_memory_rejects_non_memory_backend_hint() -> None:
    bus = MemoryEventBus()
    with pytest.raises(EventBusError, match="non-memory"):
        await bus.publish(
            make_envelope(
                EventBusTopic.WORLD_FANOUT,
                {"ok": False},
                backend_hint=EventBusBackend.KAFKA,
            )
        )


@pytest.mark.asyncio
async def test_drain_rejects_topic_and_only_together() -> None:
    bus = MemoryEventBus()
    with pytest.raises(EventBusError, match="topic or only"):
        await bus.drain(EventBusTopic.WORLD_FANOUT, only={EventBusTopic.WORLD_FANOUT})


@pytest.mark.asyncio
async def test_world_engine_wires_default_event_bus() -> None:
    engine = WorldEngine(
        world_id="blizzard",
        capacity=10,
        seed_builtin_places=False,
        seed_builtin_waddles=False,
        seed_builtin_tables=False,
        seed_builtin_games=False,
    )
    assert isinstance(engine.event_bus, MemoryEventBus)
    assert engine.event_bus.backend is EventBusBackend.MEMORY

    custom = MemoryEventBus()
    engine2 = WorldEngine(
        world_id="frost",
        capacity=10,
        event_bus=custom,
        seed_builtin_places=False,
        seed_builtin_waddles=False,
        seed_builtin_tables=False,
        seed_builtin_games=False,
    )
    assert engine2.event_bus is custom
