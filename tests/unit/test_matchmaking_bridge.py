"""MatchmakingBridge ↔ MatchService + WorldEngine wiring."""

from __future__ import annotations

import pytest

from timesio.domain.match import MatchService, WaddleDefinition
from timesio.domain.matchmaking import (
    MatchmakingBridge,
    MatchmakingEnqueueRequest,
    MatchmakingError,
    MemoryMatchmaker,
    MemoryMatchmakingBus,
)
from timesio.domain.room import RoomService
from timesio.domain.world import WorldEngine
from timesio.enums import MatchKind, MatchmakingBusTopic, MatchmakingTicketStatus


@pytest.mark.asyncio
async def test_bridge_form_publish_and_apply_on_host() -> None:
    rooms = RoomService()
    matches = MatchService(rooms=rooms)
    bridge = MatchmakingBridge(
        cluster=MemoryMatchmaker(),
        bus=MemoryMatchmakingBus(),
        matches=matches,
        world_id="blizzard",
    )

    await bridge.enqueue_local(
        10,
        seat_count=2,
        preferred_waddle_id=42,
        room_ext_id=100,
        arena_ext_id=900,
    )
    await bridge.enqueue(
        MatchmakingEnqueueRequest(
            penguin_id=20,
            world_id="frost",
            seat_count=2,
            preferred_waddle_id=42,
            room_ext_id=100,
            arena_ext_id=900,
        )
    )

    assignments = await bridge.form_and_publish()
    assert len(assignments) == 1
    assignment = assignments[0]
    assert bridge.pending_for_penguin(10) == assignment

    bus_msgs = await bridge.drain_bus(MatchmakingBusTopic.ASSIGNMENTS)
    assert len(bus_msgs) == 1
    assert bus_msgs[0].event.assignment == assignment

    match = await bridge.apply_assignment(assignment)
    assert match is not None
    assert match.definition.waddle_id == 42
    assert match.definition.arena_ext_id == 900
    assert matches.get(42) is match

    # Idempotent register path when lobby already exists.
    again = await bridge.apply_assignment(assignment)
    assert again is match


@pytest.mark.asyncio
async def test_apply_assignment_skips_non_host_world() -> None:
    rooms = RoomService()
    matches = MatchService(rooms=rooms)
    bridge = MatchmakingBridge(matches=matches, world_id="frost")
    await bridge.enqueue_local(1, preferred_waddle_id=9, room_ext_id=100)
    await bridge.enqueue(
        MatchmakingEnqueueRequest(
            penguin_id=2,
            world_id="blizzard",
            preferred_waddle_id=9,
            room_ext_id=100,
            seat_count=2,
        )
    )
    # Host is first enqueued world (frost).
    [assignment] = await bridge.form_and_publish()
    assert assignment.host_world_id == "frost"

    other = MatchmakingBridge(matches=MatchService(rooms=RoomService()), world_id="blizzard")
    assert await other.apply_assignment(assignment) is None
    assert other.matches.get(9) is None


@pytest.mark.asyncio
async def test_apply_assignment_requires_bound_match_service() -> None:
    bridge = MatchmakingBridge(world_id="blizzard")
    await bridge.enqueue_local(1, preferred_waddle_id=3, room_ext_id=100)
    await bridge.enqueue(
        MatchmakingEnqueueRequest(
            penguin_id=2,
            world_id="blizzard",
            preferred_waddle_id=3,
            room_ext_id=100,
            seat_count=2,
        )
    )
    [assignment] = await bridge.form_and_publish()
    with pytest.raises(MatchmakingError, match="MatchService"):
        await bridge.apply_assignment(assignment)


@pytest.mark.asyncio
async def test_cancel_publishes_and_clears_queue() -> None:
    bridge = MatchmakingBridge()
    ticket = await bridge.enqueue_local(5)
    assert ticket.status is MatchmakingTicketStatus.QUEUED
    cancelled = await bridge.cancel(ticket.ticket_id)
    assert cancelled is not None
    assert cancelled.status is MatchmakingTicketStatus.CANCELLED
    msgs = await bridge.drain_bus(MatchmakingBusTopic.TICKETS)
    assert len(msgs) == 2  # enqueue + cancel
    assert await bridge.cancel(ticket.ticket_id) is None


@pytest.mark.asyncio
async def test_local_lobby_snapshot_and_world_engine_wiring() -> None:
    engine = WorldEngine(world_id="blizzard", capacity=50)
    assert engine.matches is not None
    assert engine.matchmaking is not None
    assert engine.matchmaking.matches is engine.matches
    assert engine.matchmaking.world_id == "blizzard"

    snap = engine.matchmaking.local_lobby_snapshot()
    assert any(row["waddle_id"] == 1 for row in snap)

    custom_matches = MatchService(rooms=RoomService())
    custom_matches.register(
        WaddleDefinition(
            waddle_id=99,
            room_ext_id=110,
            seat_count=2,
            kind=MatchKind.WADDLE,
        )
    )
    custom_bridge = MatchmakingBridge(world_id="other")
    engine2 = WorldEngine(
        world_id="frost",
        capacity=10,
        matches=custom_matches,
        matchmaking=custom_bridge,
        seed_builtin_places=False,
        seed_builtin_waddles=False,
        seed_builtin_tables=False,
        seed_builtin_games=False,
    )
    assert engine2.matchmaking.matches is custom_matches
    assert engine2.matchmaking.world_id == "frost"
    assert engine2.matchmaking.local_lobby_snapshot()[0]["waddle_id"] == 99

    applied = await engine2.matchmaking.apply_pending_for_host()
    assert applied == []
