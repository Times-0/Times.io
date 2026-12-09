"""Memory matchmaking cluster + thin bus stubs."""

from __future__ import annotations

import pytest

from timesio.domain.matchmaking import (
    MatchmakingBusMessage,
    MatchmakingEnqueueRequest,
    MatchmakingError,
    MatchmakingEvent,
    MemoryMatchmaker,
    MemoryMatchmakingBus,
)
from timesio.enums import (
    MatchKind,
    MatchmakingBusTopic,
    MatchmakingEventKind,
    MatchmakingTicketStatus,
)


@pytest.mark.asyncio
async def test_enqueue_form_cancel_and_events() -> None:
    cluster = MemoryMatchmaker()
    t1 = await cluster.enqueue(
        MatchmakingEnqueueRequest(
            penguin_id=10,
            world_id="blizzard",
            seat_count=2,
            preferred_waddle_id=7,
            room_ext_id=100,
            arena_ext_id=900,
        )
    )
    assert t1.status is MatchmakingTicketStatus.QUEUED
    assert await cluster.ticket_for_penguin(10) == t1

    with pytest.raises(MatchmakingError, match="already queued"):
        await cluster.enqueue(
            MatchmakingEnqueueRequest(penguin_id=10, world_id="blizzard", seat_count=2)
        )

    await cluster.enqueue(
        MatchmakingEnqueueRequest(
            penguin_id=20,
            world_id="frost",
            seat_count=2,
            preferred_waddle_id=7,
            room_ext_id=100,
            arena_ext_id=900,
        )
    )
    queued = await cluster.list_queued(kind=MatchKind.WADDLE, rules_key="stub")
    assert {row.penguin_id for row in queued} == {10, 20}

    formed = await cluster.try_form_matches()
    assert len(formed) == 1
    assignment = formed[0]
    assert assignment.host_world_id == "blizzard"
    assert assignment.waddle_id == 7
    assert assignment.arena_ext_id == 900
    assert [m.penguin_id for m in assignment.members] == [10, 20]
    assert [m.seat_index for m in assignment.members] == [0, 1]

    assert (await cluster.get_ticket(t1.ticket_id)).status is MatchmakingTicketStatus.MATCHED
    assert await cluster.ticket_for_penguin(10) is None
    assert await cluster.list_queued() == []

    events = await cluster.drain_events()
    kinds = [event.kind for event in events]
    assert kinds.count(MatchmakingEventKind.TICKET_ENQUEUED) == 2
    assert MatchmakingEventKind.MATCH_FORMED in kinds
    assert await cluster.drain_events() == []

    orphan = await cluster.enqueue(
        MatchmakingEnqueueRequest(penguin_id=30, world_id="blizzard", seat_count=2)
    )
    cancelled = await cluster.cancel(orphan.ticket_id)
    assert cancelled is not None
    assert cancelled.status is MatchmakingTicketStatus.CANCELLED
    assert await cluster.cancel(orphan.ticket_id) is None
    assert await cluster.try_form_matches() == []


@pytest.mark.asyncio
async def test_form_allocates_waddle_id_when_unset() -> None:
    cluster = MemoryMatchmaker(next_waddle_id=50_000)
    await cluster.enqueue(MatchmakingEnqueueRequest(penguin_id=1, world_id="a", seat_count=2))
    await cluster.enqueue(MatchmakingEnqueueRequest(penguin_id=2, world_id="b", seat_count=2))
    formed = await cluster.try_form_matches(limit=1)
    assert formed[0].waddle_id == 50_000
    assert formed[0].room_ext_id == 100


@pytest.mark.asyncio
async def test_memory_bus_topic_drain() -> None:
    bus = MemoryMatchmakingBus()
    ticket_event = MatchmakingEvent(
        kind=MatchmakingEventKind.TICKET_ENQUEUED,
        topic=MatchmakingBusTopic.TICKETS,
    )
    assign_event = MatchmakingEvent(
        kind=MatchmakingEventKind.ASSIGNMENT_PUBLISHED,
        topic=MatchmakingBusTopic.ASSIGNMENTS,
    )
    await bus.publish(MatchmakingBusMessage(topic=MatchmakingBusTopic.TICKETS, event=ticket_event))
    await bus.publish(
        MatchmakingBusMessage(topic=MatchmakingBusTopic.ASSIGNMENTS, event=assign_event)
    )

    only_assign = await bus.drain(MatchmakingBusTopic.ASSIGNMENTS)
    assert len(only_assign) == 1
    assert only_assign[0].topic is MatchmakingBusTopic.ASSIGNMENTS

    rest = await bus.drain()
    assert len(rest) == 1
    assert rest[0].topic is MatchmakingBusTopic.TICKETS
    assert await bus.drain() == []
