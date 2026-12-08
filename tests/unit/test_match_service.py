"""Unit tests for match/waddle lobby, start, moves, settle, disconnect."""

from __future__ import annotations

import pytest

from timesio.domain.economy import EconomyService, MemoryEconomyStore
from timesio.domain.match import (
    MatchService,
    MatchSettler,
    Participant,
    StubMatchRules,
    WaddleDefinition,
)
from timesio.domain.player import PlayerRuntime
from timesio.domain.room import RoomDefinition, RoomService
from timesio.domain.session import memory_session
from timesio.domain.world import WorldEngine
from timesio.enums import MatchFailureKind, MatchKind, MatchPhase, RoomKind
from timesio.errors import MatchError


def _player(pid: int, **kwargs: object) -> PlayerRuntime:
    return PlayerRuntime(penguin_id=pid, nickname=f"p{pid}", **kwargs)  # type: ignore[arg-type]


def _rooms() -> RoomService:
    rooms = RoomService()
    rooms.register(
        RoomDefinition(internal_id=1, ext_id=100, name="town", kind=RoomKind.PLACE, max_users=80)
    )
    rooms.register(
        RoomDefinition(
            internal_id=900,
            ext_id=900,
            name="arena",
            kind=RoomKind.MATCH_ARENA,
            max_users=4,
        )
    )
    return rooms


def _matches(rooms: RoomService | None = None) -> MatchService:
    svc_rooms = rooms or _rooms()
    economy = EconomyService(store=MemoryEconomyStore())
    matches = MatchService(rooms=svc_rooms, economy=economy)
    matches.register(
        WaddleDefinition(
            waddle_id=1,
            room_ext_id=100,
            seat_count=2,
            kind=MatchKind.WADDLE,
            arena_ext_id=900,
            rules_key="stub",
        )
    )
    return matches


@pytest.mark.asyncio
async def test_join_leave_before_full_updates_seats() -> None:
    matches = _matches()
    a = memory_session("a", _player(1))
    await matches.rooms.join(a, 100)

    joined = await matches.join_waddle(a, 1)
    assert not isinstance(joined, MatchError)
    assert joined.seat_index == 0
    assert joined.started is False
    assert a.player is not None and a.player.waddling is True
    assert any(p.startswith("%xt%jw%1%1%") for p in a.outbound)
    assert any(p.startswith("%xt%uw%1%1%1%0%") for p in a.outbound)

    left = await matches.leave_waddle(a)
    assert not isinstance(left, MatchError)
    assert a.player.waddling is False
    assert any(p.startswith("%xt%lw%1%1%") for p in a.outbound)
    match = matches.get(1)
    assert match is not None
    assert match.seat_tokens() == ("0", "0")


@pytest.mark.asyncio
async def test_seat_fill_starts_match_and_moves_to_arena() -> None:
    matches = _matches()
    a = memory_session("a", _player(1))
    b = memory_session("b", _player(2))
    await matches.rooms.join(a, 100)
    await matches.rooms.join(b, 100)
    a.outbound.clear()
    b.outbound.clear()

    first = await matches.join_waddle(a, 1)
    assert not isinstance(first, MatchError)
    assert first.started is False

    second = await matches.join_waddle(b, 1)
    assert not isinstance(second, MatchError)
    assert second.started is True
    assert any(p.startswith("%xt%sw%") for p in a.outbound)
    assert any(p.startswith("%xt%sw%") for p in b.outbound)

    assert a.player is not None and b.player is not None
    assert a.player.waddling is False and b.player.waddling is False
    assert a.player.playing is True and b.player.playing is True
    assert matches.rooms.room_of(1) is matches.rooms.get_by_ext(900)
    assert matches.rooms.room_of(2) is matches.rooms.get_by_ext(900)
    match = matches.get(1)
    assert match is not None
    assert match.phase is MatchPhase.ACTIVE


@pytest.mark.asyncio
async def test_stub_moves_settle_coins_and_teardown() -> None:
    matches = _matches()
    store = matches.economy.store
    assert isinstance(store, MemoryEconomyStore)
    a = memory_session("a", _player(1))
    b = memory_session("b", _player(2))
    await matches.rooms.join(a, 100)
    await matches.rooms.join(b, 100)
    await matches.join_waddle(a, 1)
    await matches.join_waddle(b, 1)
    a.outbound.clear()
    b.outbound.clear()

    # Stub target=5; a plays 3 then b plays 3 then a plays 3 → a wins.
    move1 = await matches.apply_move(a, "3")
    assert not isinstance(move1, MatchError)
    assert move1.input.finished is False
    assert any(p.startswith("%xt%zm%") for p in a.outbound)

    move2 = await matches.apply_move(b, "3")
    assert not isinstance(move2, MatchError)

    a.outbound.clear()
    b.outbound.clear()
    move3 = await matches.apply_move(a, "3")
    assert not isinstance(move3, MatchError)
    assert move3.input.finished is True
    assert move3.settled
    assert any(p.startswith("%xt%zo%") for p in a.outbound)
    assert any(p.startswith("%xt%zo%") for p in b.outbound)

    # score 6 → round(6/10)=1 coin for winner seat; seat1 score 3 → 0 coins
    assert await matches.economy.balance(1) == 1
    assert await matches.economy.balance(2) == 0
    assert a.player is not None and a.player.playing is False
    # Restored to host town after arena teardown.
    assert matches.rooms.room_of(1) is matches.rooms.get_by_ext(100)
    lobby = matches.get(1)
    assert lobby is not None
    assert lobby.phase is MatchPhase.LOBBY


@pytest.mark.asyncio
async def test_wrong_turn_and_invalid_move() -> None:
    matches = _matches()
    a = memory_session("a", _player(1))
    b = memory_session("b", _player(2))
    await matches.rooms.join(a, 100)
    await matches.rooms.join(b, 100)
    await matches.join_waddle(a, 1)
    await matches.join_waddle(b, 1)

    err = await matches.apply_move(b, "2")
    assert isinstance(err, MatchError)
    assert err.kind is MatchFailureKind.NOT_YOUR_TURN

    err2 = await matches.apply_move(a, "9")
    assert isinstance(err2, MatchError)
    assert err2.kind is MatchFailureKind.INVALID_MOVE


@pytest.mark.asyncio
async def test_disconnect_clears_lobby_seat() -> None:
    engine = WorldEngine(world_id="1", capacity=50)
    assert engine.matches is not None
    a = memory_session("a", _player(1))
    await engine.attach_session(a, a.player)  # type: ignore[arg-type]
    await engine.rooms.join(a, 100)
    joined = await engine.matches.join_waddle(a, 1)
    assert not isinstance(joined, MatchError)

    await engine.disconnect(a)
    match = engine.matches.get(1)
    assert match is not None
    assert match.seat_tokens()[0] == "0"
    assert 1 not in engine.players


@pytest.mark.asyncio
async def test_disconnect_mid_match_forfeits_and_settles() -> None:
    matches = _matches()
    a = memory_session("a", _player(1))
    b = memory_session("b", _player(2))
    await matches.rooms.join(a, 100)
    await matches.rooms.join(b, 100)
    await matches.join_waddle(a, 1)
    await matches.join_waddle(b, 1)
    assert a.player is not None and a.player.playing is True

    await matches.disconnect(a)
    assert a.player.playing is False
    # Lobby reset after forfeit settle.
    lobby = matches.get(1)
    assert lobby is not None
    assert lobby.phase is MatchPhase.LOBBY
    assert b.player is not None and b.player.playing is False


@pytest.mark.asyncio
async def test_busy_and_unknown_waddle_and_wrong_room() -> None:
    matches = _matches()
    a = memory_session("a", _player(1))
    await matches.rooms.join(a, 100)

    unknown = await matches.join_waddle(a, 99)
    assert isinstance(unknown, MatchError)
    assert unknown.kind is MatchFailureKind.UNKNOWN_WADDLE

    await matches.join_waddle(a, 1)
    again = await matches.join_waddle(a, 1)
    assert isinstance(again, MatchError)
    assert again.kind is MatchFailureKind.BUSY

    b = memory_session("b", _player(2))
    # Not in host room.
    wrong = await matches.join_waddle(b, 1)
    assert isinstance(wrong, MatchError)
    assert wrong.kind is MatchFailureKind.WRONG_ROOM


@pytest.mark.asyncio
async def test_npc_participant_without_session() -> None:
    matches = _matches()
    seat = matches.seat_npc(1, penguin_id=9001, nickname="Sensei")
    assert seat.occupant is not None
    assert seat.occupant.is_npc is True
    assert isinstance(seat.occupant, Participant)
    match = matches.get(1)
    assert match is not None
    assert match.seat_tokens()[0] == "9001"


def test_settler_coin_formula_and_cap() -> None:
    economy = EconomyService(store=MemoryEconomyStore())
    settler = MatchSettler(economy=economy, divisor=10, max_coins=10_000)
    assert settler.coins_for_score(0) == 0
    assert settler.coins_for_score(15) == 2
    assert settler.coins_for_score(100_000) == 10_000
    with pytest.raises(MatchError) as exc:
        settler.coins_for_score(100_010)
    assert exc.value.kind is MatchFailureKind.SCORE_REJECTED
    with pytest.raises(MatchError):
        settler.coins_for_score(-1)


def test_stub_rules_initial_and_forfeit() -> None:
    rules = StubMatchRules(target=5)
    state = rules.initial_state(2)
    assert state["turn"] == 0
    result = rules.forfeit(state, seat_index=0, penguin_id=1)
    assert result.finished is True
    assert result.scores[0] == 0
    wire = rules.wire_state(state)
    assert wire[0] == 0
    assert wire[1] == 1
