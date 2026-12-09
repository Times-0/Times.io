"""EventBusMatchmakingAdapter behind MatchmakingBusPort / MatchmakingBridge."""

from __future__ import annotations

import pytest

from timesio.domain.event_bus import (
    MATCHMAKING_EVENT_SCHEMA,
    EventBusError,
    EventBusMatchmakingAdapter,
    MemoryEventBus,
    event_bus_topic_for_matchmaking,
    make_envelope,
    matchmaking_topic_for_event_bus,
)
from timesio.domain.matchmaking import (
    MatchmakingBridge,
    MatchmakingBusMessage,
    MatchmakingEnqueueRequest,
    MatchmakingEvent,
)
from timesio.enums import (
    EventBusTopic,
    MatchmakingBusTopic,
    MatchmakingEventKind,
)


def test_topic_mapping_roundtrip() -> None:
    assert (
        event_bus_topic_for_matchmaking(MatchmakingBusTopic.TICKETS)
        is EventBusTopic.MATCHMAKING_TICKETS
    )
    assert (
        event_bus_topic_for_matchmaking(MatchmakingBusTopic.ASSIGNMENTS)
        is EventBusTopic.MATCHMAKING_ASSIGNMENTS
    )
    assert (
        matchmaking_topic_for_event_bus(EventBusTopic.MATCHMAKING_TICKETS)
        is MatchmakingBusTopic.TICKETS
    )
    assert (
        matchmaking_topic_for_event_bus(EventBusTopic.MATCHMAKING_ASSIGNMENTS)
        is MatchmakingBusTopic.ASSIGNMENTS
    )
    with pytest.raises(EventBusError, match="not a matchmaking topic"):
        matchmaking_topic_for_event_bus(EventBusTopic.WORLD_FANOUT)


@pytest.mark.asyncio
async def test_adapter_publish_drain_preserves_non_matchmaking() -> None:
    bus = MemoryEventBus()
    adapter = EventBusMatchmakingAdapter(bus=bus)

    await bus.publish(make_envelope(EventBusTopic.SYNC_INVALIDATE, {"channel": "keep"}))
    event = MatchmakingEvent(kind=MatchmakingEventKind.TICKET_ENQUEUED)
    await adapter.publish(MatchmakingBusMessage(topic=MatchmakingBusTopic.TICKETS, event=event))

    drained = await adapter.drain()
    assert len(drained) == 1
    assert drained[0].topic is MatchmakingBusTopic.TICKETS
    assert drained[0].event.kind is MatchmakingEventKind.TICKET_ENQUEUED

    leftover = await bus.drain()
    assert len(leftover) == 1
    assert leftover[0].topic is EventBusTopic.SYNC_INVALIDATE
    assert leftover[0].payload == {"channel": "keep"}


@pytest.mark.asyncio
async def test_adapter_topic_drain_and_headers() -> None:
    bus = MemoryEventBus()
    adapter = EventBusMatchmakingAdapter(bus=bus, source="unit-test")
    await adapter.publish(
        MatchmakingBusMessage(
            topic=MatchmakingBusTopic.TICKETS,
            event=MatchmakingEvent(kind=MatchmakingEventKind.TICKET_CANCELLED),
        )
    )
    await adapter.publish(
        MatchmakingBusMessage(
            topic=MatchmakingBusTopic.ASSIGNMENTS,
            event=MatchmakingEvent(kind=MatchmakingEventKind.ASSIGNMENT_PUBLISHED),
        )
    )

    tickets = await adapter.drain(MatchmakingBusTopic.TICKETS)
    assert len(tickets) == 1
    assert tickets[0].event.kind is MatchmakingEventKind.TICKET_CANCELLED

    logged = bus.messages
    assert len(logged) == 1
    assert logged[0].topic is EventBusTopic.MATCHMAKING_ASSIGNMENTS
    assert logged[0].schema_name == MATCHMAKING_EVENT_SCHEMA
    assert logged[0].headers["source"] == "unit-test"
    assert logged[0].headers["schema"] == MATCHMAKING_EVENT_SCHEMA

    assignments = await adapter.drain(MatchmakingBusTopic.ASSIGNMENTS)
    assert len(assignments) == 1
    assert assignments[0].event.kind is MatchmakingEventKind.ASSIGNMENT_PUBLISHED


@pytest.mark.asyncio
async def test_matchmaking_bridge_with_event_bus_adapter() -> None:
    bus = MemoryEventBus()
    bridge = MatchmakingBridge(bus=EventBusMatchmakingAdapter(bus=bus))

    await bridge.enqueue_local(10, seat_count=2, preferred_waddle_id=7, room_ext_id=100)
    await bridge.enqueue(
        MatchmakingEnqueueRequest(
            penguin_id=20,
            world_id="frost",
            seat_count=2,
            preferred_waddle_id=7,
            room_ext_id=100,
        )
    )
    assignments = await bridge.form_and_publish()
    assert len(assignments) == 1

    ticket_msgs = await bridge.drain_bus(MatchmakingBusTopic.TICKETS)
    assert len(ticket_msgs) == 2
    assert all(m.topic is MatchmakingBusTopic.TICKETS for m in ticket_msgs)

    assignment_msgs = await bridge.drain_bus(MatchmakingBusTopic.ASSIGNMENTS)
    assert len(assignment_msgs) == 1
    assert assignment_msgs[0].event.assignment == assignments[0]
    assert assignment_msgs[0].event.kind is MatchmakingEventKind.ASSIGNMENT_PUBLISHED

    # Shared bus should be empty of matchmaking traffic; sync can still publish.
    await bus.publish(make_envelope(EventBusTopic.WORLD_FANOUT, {"world_id": "blizzard"}))
    assert len(await bus.drain()) == 1
