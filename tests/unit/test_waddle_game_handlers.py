"""Typed ``w#jx`` match-entry handlers — AS2 + AS3 stubs."""

from __future__ import annotations

import pytest

from timesio.domain.player import PlayerRuntime
from timesio.domain.session import memory_session
from timesio.domain.world import WorldEngine
from timesio.enums import (
    Capability,
    ConnectionPhase,
    MatchFailureKind,
    MatchPhase,
    WaddleGameAction,
    XtCategory,
    xt_action_key,
)
from timesio.errors import MatchError
from timesio.protocol.codec import decode_packet
from timesio.protocol.handlers import JoinGameBody, build_world_router, waddle_game_router
from timesio.protocol.packets import JoinGamePacket
from timesio.protocol.router import HandlerDeps, body_from_packet


def _player(pid: int, **kwargs: object) -> PlayerRuntime:
    kwargs.setdefault("nickname", f"p{pid}")
    return PlayerRuntime(penguin_id=pid, **kwargs)  # type: ignore[arg-type]


def test_waddle_game_action_keys_and_body() -> None:
    assert xt_action_key(XtCategory.WADDLE_GAME, WaddleGameAction.JOIN_GAME) == "w#jx"
    assert waddle_game_router.resolve_action(WaddleGameAction.JOIN_GAME) == "w#jx"
    assert XtCategory.WADDLE_GAME.value == "w"
    assert XtCategory.WADDLE.value == "z"

    packet = decode_packet("%xt%w%jx%-1%100%1%")
    body = body_from_packet(JoinGameBody, packet)
    assert body == JoinGameBody(room_ext_id=100, waddle_id=1)


@pytest.mark.asyncio
async def test_join_game_seats_and_acks_jx_for_as2_and_as3() -> None:
    router = build_world_router()
    for capability in (Capability.AS2, Capability.AS3):
        engine = WorldEngine(world_id="1", capacity=50)
        assert engine.matches is not None
        session = memory_session(
            f"s-{capability.value}",
            _player(10 + (0 if capability is Capability.AS2 else 1), capability=capability),
        )
        await engine.attach_session(session, session.player)  # type: ignore[arg-type]
        await engine.rooms.join(session, 100)
        session.phase = ConnectionPhase.WORLD
        session.outbound.clear()

        ok = await router.dispatch(
            ConnectionPhase.WORLD,
            decode_packet("%xt%w%jx%-1%100%1%"),
            HandlerDeps().bind(session, engine),
            session=session,
        )
        assert ok is True
        assert session.player is not None
        assert session.player.waddling is True
        assert any(p.startswith("%xt%jw%") for p in session.outbound)
        assert any(p.startswith("%xt%uw%") for p in session.outbound)
        assert any(p.startswith("%xt%jx%") for p in session.outbound)
        assert JoinGamePacket(room_id=1, ext_id=100).encode() in session.outbound


@pytest.mark.asyncio
async def test_join_game_fills_waddle_and_moves_to_arena() -> None:
    engine = WorldEngine(world_id="1", capacity=50)
    assert engine.matches is not None
    a = memory_session("a", _player(1, capability=Capability.AS2))
    b = memory_session("b", _player(2, capability=Capability.AS3))
    await engine.attach_session(a, a.player)  # type: ignore[arg-type]
    await engine.attach_session(b, b.player)  # type: ignore[arg-type]
    await engine.rooms.join(a, 100)
    await engine.rooms.join(b, 100)
    a.phase = ConnectionPhase.WORLD
    b.phase = ConnectionPhase.WORLD

    router = build_world_router()
    await router.dispatch(
        ConnectionPhase.WORLD,
        decode_packet("%xt%w%jx%-1%100%1%"),
        HandlerDeps().bind(a, engine),
        session=a,
    )
    await router.dispatch(
        ConnectionPhase.WORLD,
        decode_packet("%xt%w%jx%-1%100%1%"),
        HandlerDeps().bind(b, engine),
        session=b,
    )

    assert a.player is not None and a.player.playing is True
    assert b.player is not None and b.player.playing is True
    assert any(p.startswith("%xt%sw%") for p in a.outbound)
    assert any(p.startswith("%xt%sw%") for p in b.outbound)
    # Filler's ``w#jx`` ack uses the arena after start; first seat already acked in town.
    assert "%xt%jx%900%900%" in b.outbound
    match = engine.matches.get(1)
    assert match is not None
    assert match.phase is MatchPhase.ACTIVE


@pytest.mark.asyncio
async def test_join_game_ack_when_already_seated() -> None:
    engine = WorldEngine(world_id="1", capacity=50)
    assert engine.matches is not None
    session = memory_session("a", _player(1))
    await engine.attach_session(session, session.player)  # type: ignore[arg-type]
    await engine.rooms.join(session, 100)
    session.phase = ConnectionPhase.WORLD

    first = await engine.matches.join_game(session, 100, 1)
    assert not isinstance(first, MatchError)
    assert first.seated is True
    session.outbound.clear()

    again = await engine.matches.join_game(session, 100, 1)
    assert not isinstance(again, MatchError)
    assert again.seated is False
    assert again.packet.encode() in session.outbound
    assert not any(p.startswith("%xt%jw%") for p in session.outbound)


@pytest.mark.asyncio
async def test_join_game_unknown_and_wrong_room() -> None:
    engine = WorldEngine(world_id="1", capacity=50)
    assert engine.matches is not None
    session = memory_session("a", _player(1))
    await engine.attach_session(session, session.player)  # type: ignore[arg-type]
    await engine.rooms.join(session, 100)

    unknown = await engine.matches.join_game(session, 100, 99)
    assert isinstance(unknown, MatchError)
    assert unknown.kind is MatchFailureKind.UNKNOWN_WADDLE

    wrong = await engine.matches.join_game(session, 200, 1)
    assert isinstance(wrong, MatchError)
    assert wrong.kind is MatchFailureKind.WRONG_ROOM


@pytest.mark.asyncio
async def test_join_game_moves_player_into_host_room_when_needed() -> None:
    engine = WorldEngine(world_id="1", capacity=50)
    assert engine.matches is not None
    session = memory_session("a", _player(1))
    await engine.attach_session(session, session.player)  # type: ignore[arg-type]
    # Not yet in town (host room 100).
    session.phase = ConnectionPhase.WORLD

    result = await engine.matches.join_game(session, 100, 1)
    assert not isinstance(result, MatchError)
    assert result.seated is True
    assert session.player is not None
    assert session.player.room_id == 1
    assert session.player.waddling is True
