"""Sled Racing Ski Hill waddle → arena active match XT loop.

Clean-room: Timeline SledRacing ``startWaddle`` / ``joinGame`` / ``sz Sled`` /
``zm`` / leave ``cz`` as primary + Club Penguin wiki Ski Hill tracks / payouts;
MIT Houdini ``SledRacingLogic`` secondary (arena ``999``, ``uz`` roster,
``zo`` finish-order payouts). No GPL Timeline source.
"""

from __future__ import annotations

import pytest

from timesio.domain.match import waddle_game_wire_name
from timesio.domain.match_rules.sled import (
    SKI_HILL_EXT_ID,
    SLED_ARENA_EXT_ID,
    SLED_TRACK_DEFS,
)
from timesio.domain.player import PlayerRuntime
from timesio.domain.session import memory_session
from timesio.domain.world import WorldEngine
from timesio.enums import (
    Capability,
    ConnectionPhase,
    MatchPhase,
    MatchRulesKey,
    WaddleAction,
    XtCategory,
    xt_action_key,
)
from timesio.errors import MatchError
from timesio.protocol.codec import decode_packet
from timesio.protocol.handlers import build_world_router, waddle_router
from timesio.protocol.packets import (
    CloseTableGamePacket,
    GameMovePacket,
    GameOverPacket,
    JoinSledGamePacket,
    StartTableGamePacket,
    StartWaddlePacket,
    UpdateSledGamePacket,
)
from timesio.protocol.router import HandlerDeps

# Bunny Hill — 2 seats (wiki / Timeline track 102).
BUNNY_HILL_WADDLE = 102
assert SLED_TRACK_DEFS[2] == (BUNNY_HILL_WADDLE, 2)


def _player(
    pid: int,
    *,
    capability: Capability = Capability.AS3,
    color: int = 1,
    hand: int = 0,
) -> PlayerRuntime:
    return PlayerRuntime(
        penguin_id=pid,
        nickname=f"p{pid}",
        capability=capability,
        color=color,
        hand=hand,
    )


def test_sled_waddle_game_wire_name_and_packets() -> None:
    assert xt_action_key(XtCategory.WADDLE, WaddleAction.JOIN_TABLE_GAME) == "z#jz"
    assert waddle_router.resolve_action(WaddleAction.JOIN_TABLE_GAME) == "z#jz"
    assert waddle_game_wire_name(MatchRulesKey.SLED.value) == "Sled"
    assert StartTableGamePacket(game_name="Sled").encode() == "%xt%sz%Sled%"
    assert (
        JoinSledGamePacket(
            seat_index=0,
            nickname="Hero",
            color=14,
            tube=5021,
        ).encode()
        == "%xt%jz%0%Hero%14%5021%"
    )
    assert (
        UpdateSledGamePacket(
            players=("Hero|14|5021|Hero", "Sidekick|1|0|Sidekick")
        ).encode()
        == "%xt%uz%2%Hero|14|5021|Hero%Sidekick|1|0|Sidekick%"
    )
    assert (
        StartWaddlePacket(
            room_id=SLED_ARENA_EXT_ID,
            waddle_id=BUNNY_HILL_WADDLE,
            seat_count=2,
        ).encode()
        == f"%xt%sw%{SLED_ARENA_EXT_ID}%{BUNNY_HILL_WADDLE}%2%"
    )
    assert (
        GameMovePacket(
            room_id=SLED_ARENA_EXT_ID,
            seat_index=0,
            move=(1.5, 2.0, 3.0),
        ).encode()
        == f"%xt%zm%{SLED_ARENA_EXT_ID}%0%1.5%2.0%3.0%"
    )


@pytest.mark.asyncio
@pytest.mark.parametrize("capability", [Capability.AS2, Capability.AS3])
async def test_sled_waddle_join_start_move_settle(capability: Capability) -> None:
    engine = WorldEngine(world_id="1", capacity=50)
    assert engine.matches is not None
    a = memory_session("a", _player(1, capability=capability, color=5, hand=5021))
    b = memory_session("b", _player(2, capability=capability, color=8, hand=0))
    await engine.attach_session(a, a.player)  # type: ignore[arg-type]
    await engine.attach_session(b, b.player)  # type: ignore[arg-type]
    await engine.rooms.join(a, SKI_HILL_EXT_ID)
    await engine.rooms.join(b, SKI_HILL_EXT_ID)
    a.phase = ConnectionPhase.WORLD
    b.phase = ConnectionPhase.WORLD
    router = build_world_router()

    join_wire = f"%xt%z%jw%-1%{BUNNY_HILL_WADDLE}%"
    await router.dispatch(
        ConnectionPhase.WORLD,
        decode_packet(join_wire),
        HandlerDeps().bind(a, engine),
        session=a,
    )
    await router.dispatch(
        ConnectionPhase.WORLD,
        decode_packet(join_wire),
        HandlerDeps().bind(b, engine),
        session=b,
    )

    match = engine.matches.get(BUNNY_HILL_WADDLE)
    assert match is not None
    assert match.definition.rules_key == MatchRulesKey.SLED.value
    assert match.phase is MatchPhase.READY
    assert a.player is not None and b.player is not None
    assert a.player.playing is False and b.player.playing is False
    assert a.player.room_id == SLED_ARENA_EXT_ID
    assert b.player.room_id == SLED_ARENA_EXT_ID
    sw = StartWaddlePacket(
        room_id=SLED_ARENA_EXT_ID,
        waddle_id=BUNNY_HILL_WADDLE,
        seat_count=2,
    ).encode()
    assert sw in a.outbound
    assert sw in b.outbound

    a.outbound.clear()
    b.outbound.clear()
    ok_gz = await router.dispatch(
        ConnectionPhase.WORLD,
        decode_packet("%xt%z%gz%-1%"),
        HandlerDeps().bind(a, engine),
        session=a,
    )
    assert ok_gz is True
    assert any(p.startswith(f"%xt%gz%{SLED_ARENA_EXT_ID}%2%0%") for p in a.outbound)

    a.outbound.clear()
    b.outbound.clear()
    await router.dispatch(
        ConnectionPhase.WORLD,
        decode_packet("%xt%z%jz%-1%"),
        HandlerDeps().bind(a, engine),
        session=a,
    )
    assert (
        JoinSledGamePacket(
            seat_index=0,
            nickname="p1",
            color=5,
            tube=5021,
        ).encode()
        in a.outbound
    )
    uz_one = UpdateSledGamePacket(players=("p1|5|5021|p1",)).encode()
    assert uz_one in a.outbound
    assert uz_one in b.outbound
    assert a.player.playing is True
    assert match.phase is MatchPhase.READY
    assert StartTableGamePacket(game_name="Sled").encode() not in a.outbound

    a.outbound.clear()
    b.outbound.clear()
    await router.dispatch(
        ConnectionPhase.WORLD,
        decode_packet("%xt%z%jz%-1%"),
        HandlerDeps().bind(b, engine),
        session=b,
    )
    assert (
        JoinSledGamePacket(
            seat_index=1,
            nickname="p2",
            color=8,
            tube=0,
        ).encode()
        in b.outbound
    )
    assert StartTableGamePacket(game_name="Sled").encode() in a.outbound
    assert StartTableGamePacket(game_name="Sled").encode() in b.outbound
    assert match.phase is MatchPhase.ACTIVE

    a.outbound.clear()
    b.outbound.clear()
    await router.dispatch(
        ConnectionPhase.WORLD,
        decode_packet("%xt%z%zm%-1%0%10%20%1.5%"),
        HandlerDeps().bind(a, engine),
        session=a,
    )
    assert (
        GameMovePacket(
            room_id=SLED_ARENA_EXT_ID,
            seat_index=0,
            move=(10.0, 20.0, 1.5),
        ).encode()
        in a.outbound
    )
    assert (
        GameMovePacket(
            room_id=SLED_ARENA_EXT_ID,
            seat_index=0,
            move=(10.0, 20.0, 1.5),
        ).encode()
        in b.outbound
    )

    a.outbound.clear()
    b.outbound.clear()
    await router.dispatch(
        ConnectionPhase.WORLD,
        decode_packet("%xt%z%zo%-1%0%"),
        HandlerDeps().bind(a, engine),
        session=a,
    )
    assert not any(p.startswith("%xt%zo%") for p in a.outbound)

    await router.dispatch(
        ConnectionPhase.WORLD,
        decode_packet("%xt%z%zo%-1%0%"),
        HandlerDeps().bind(b, engine),
        session=b,
    )
    # Finish-order payouts [20, 10] via MatchSettler (``zo`` while still in arena).
    assert GameOverPacket(room_id=SLED_ARENA_EXT_ID, coins=20).encode() in a.outbound
    assert GameOverPacket(room_id=SLED_ARENA_EXT_ID, coins=10).encode() in b.outbound
    assert await engine.economy.balance(1) == 20
    assert await engine.economy.balance(2) == 10
    assert a.player.playing is False
    assert b.player.playing is False
    assert a.player.room_id == SKI_HILL_EXT_ID
    assert b.player.room_id == SKI_HILL_EXT_ID
    lobby = engine.matches.get(BUNNY_HILL_WADDLE)
    assert lobby is not None
    assert lobby.phase is MatchPhase.LOBBY


@pytest.mark.asyncio
async def test_sled_mid_match_leave_forfeits() -> None:
    engine = WorldEngine(world_id="1", capacity=50)
    assert engine.matches is not None
    a = memory_session("a", _player(1))
    b = memory_session("b", _player(2))
    await engine.attach_session(a, a.player)  # type: ignore[arg-type]
    await engine.attach_session(b, b.player)  # type: ignore[arg-type]
    await engine.rooms.join(a, SKI_HILL_EXT_ID)
    await engine.rooms.join(b, SKI_HILL_EXT_ID)

    await engine.matches.join_waddle(a, BUNNY_HILL_WADDLE)
    await engine.matches.join_waddle(b, BUNNY_HILL_WADDLE)
    await engine.matches.join_match_game(a)
    started = await engine.matches.join_match_game(b)
    assert not isinstance(started, MatchError)
    assert started.started is True

    a.outbound.clear()
    b.outbound.clear()
    left = await engine.matches.leave_waddle(a)
    assert not isinstance(left, MatchError)
    assert CloseTableGamePacket(nickname="p1").encode() in b.outbound
    assert any(p.startswith("%xt%zo%") for p in b.outbound)
    assert a.player is not None and a.player.playing is False
    assert a.player.room_id == SKI_HILL_EXT_ID


@pytest.mark.asyncio
async def test_sled_ready_leave_restores_ski_hill() -> None:
    engine = WorldEngine(world_id="1", capacity=50)
    assert engine.matches is not None
    a = memory_session("a", _player(1))
    b = memory_session("b", _player(2))
    await engine.attach_session(a, a.player)  # type: ignore[arg-type]
    await engine.attach_session(b, b.player)  # type: ignore[arg-type]
    await engine.rooms.join(a, SKI_HILL_EXT_ID)
    await engine.rooms.join(b, SKI_HILL_EXT_ID)
    await engine.matches.join_waddle(a, BUNNY_HILL_WADDLE)
    await engine.matches.join_waddle(b, BUNNY_HILL_WADDLE)
    match = engine.matches.get(BUNNY_HILL_WADDLE)
    assert match is not None
    assert match.phase is MatchPhase.READY
    assert a.player is not None
    assert a.player.room_id == SLED_ARENA_EXT_ID

    left = await engine.matches.leave_waddle(a)
    assert not isinstance(left, MatchError)
    assert a.player.room_id == SKI_HILL_EXT_ID
    assert a.player.playing is False
    assert engine.matches.match_of(1) is None
