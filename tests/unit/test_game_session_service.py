"""Solo mini-game session service — enter / score / leave."""

from __future__ import annotations

import pytest

from timesio.domain.economy import MemoryEconomyStore
from timesio.domain.game_session import GameSessionService, ScoreCreditMode
from timesio.domain.games import CART_SURFER, ICE_FISHING
from timesio.domain.player import PlayerRuntime
from timesio.domain.session import memory_session
from timesio.domain.world import WorldEngine
from timesio.enums import MatchFailureKind, RoomKind
from timesio.errors import MatchError


def _player(pid: int, **kwargs: object) -> PlayerRuntime:
    kwargs.setdefault("nickname", f"p{pid}")
    return PlayerRuntime(penguin_id=pid, **kwargs)  # type: ignore[arg-type]


@pytest.mark.asyncio
async def test_seed_registers_cart_and_fish_arcade_rooms() -> None:
    engine = WorldEngine(world_id="1", capacity=50)
    assert engine.games is not None
    assert engine.games.get(905) == CART_SURFER
    assert engine.games.get(904) == ICE_FISHING
    cart_room = engine.rooms.get_by_ext(905)
    fish_room = engine.rooms.get_by_ext(904)
    assert cart_room is not None and cart_room.kind is RoomKind.ARCADE
    assert fish_room is not None and fish_room.kind is RoomKind.ARCADE


@pytest.mark.asyncio
async def test_enter_score_leave_cart_surfer_raw_coins() -> None:
    engine = WorldEngine(world_id="1", capacity=50)
    assert engine.games is not None
    store = engine.economy.store if engine.economy is not None else None
    assert isinstance(store, MemoryEconomyStore)

    session = memory_session("a", _player(1))
    await engine.rooms.join(session, 100)

    entered = await engine.games.enter(session, 905)
    assert not isinstance(entered, MatchError)
    assert session.player is not None
    assert session.player.playing is True
    assert engine.rooms.room_of(1) is engine.rooms.get_by_ext(905)
    assert entered.session.return_ext_id == 100

    session.outbound.clear()
    scored = await engine.games.score(session, 80)
    assert not isinstance(scored, MatchError)
    assert scored.coins == 80  # raw_score mode
    assert await engine.economy.balance(1) == 80  # type: ignore[union-attr]
    assert any(p.startswith("%xt%zo%") for p in session.outbound)
    assert "%xt%zo%" in session.outbound[0] or session.outbound[0].startswith("%xt%zo%")

    left = await engine.games.leave(session, restore_room=True)
    assert left.session is not None
    assert session.player.playing is False
    assert engine.rooms.room_of(1) is engine.rooms.get_by_ext(100)
    assert engine.games.session_of(1) is None


@pytest.mark.asyncio
async def test_ice_fishing_score_rejected_over_cap() -> None:
    engine = WorldEngine(world_id="1", capacity=50)
    assert engine.games is not None
    session = memory_session("a", _player(1))
    await engine.rooms.join(session, 100)
    await engine.games.enter(session, 904)

    err = await engine.games.score(session, 50_000)
    assert isinstance(err, MatchError)
    assert err.kind is MatchFailureKind.SCORE_REJECTED


@pytest.mark.asyncio
async def test_divide_by_ten_mode() -> None:
    from timesio.domain.game_session import MiniGameDefinition
    from timesio.domain.room import RoomService

    games = GameSessionService(RoomService(), seed_builtin=False)
    games.register(
        MiniGameDefinition(
            key="astro",
            name="Astro Barrier",
            room_ext_id=901,
            score_mode=ScoreCreditMode.DIVIDE_BY_TEN,
        )
    )
    definition = games.get(901)
    assert definition is not None
    assert games.coins_for_score(definition, 55) == 6


@pytest.mark.asyncio
async def test_unknown_game_and_busy() -> None:
    engine = WorldEngine(world_id="1", capacity=50)
    assert engine.games is not None
    session = memory_session("a", _player(1))
    await engine.rooms.join(session, 100)

    err = await engine.games.enter(session, 9999)
    assert isinstance(err, MatchError)
    assert err.kind is MatchFailureKind.WRONG_ROOM

    session.player.playing = True  # type: ignore[union-attr]
    busy = await engine.games.enter(session, 905)
    assert isinstance(busy, MatchError)
    assert busy.kind is MatchFailureKind.BUSY
