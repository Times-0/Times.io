"""Typed ``u#sma`` / ``sj`` / ``sl`` / ``sg`` / ``followpath`` handlers — AS2 + AS3."""

from __future__ import annotations

import pytest

from timesio.domain.player import PlayerRuntime
from timesio.domain.session import memory_session
from timesio.domain.world import WorldEngine
from timesio.enums import (
    Capability,
    ConnectionPhase,
    ModeratorLevel,
    UserAction,
    XtCategory,
    xt_action_key,
)
from timesio.protocol.codec import decode_packet
from timesio.protocol.handlers import (
    FollowPathBody,
    SendJokeBody,
    SendMascotMessageBody,
    SendStageLineBody,
    SendTourGuideBody,
    build_world_router,
    user_router,
)
from timesio.protocol.packets import (
    FollowPathPacket,
    SendJokePacket,
    SendMascotMessagePacket,
    SendStageLinePacket,
    SendTourGuidePacket,
)
from timesio.protocol.router import HandlerDeps, body_from_packet


def _player(pid: int, **kwargs: object) -> PlayerRuntime:
    kwargs.setdefault("nickname", f"p{pid}")
    return PlayerRuntime(penguin_id=pid, **kwargs)  # type: ignore[arg-type]


def test_player_action_keys_and_bodies() -> None:
    assert xt_action_key(XtCategory.USER, UserAction.SEND_MASCOT_MESSAGE) == "u#sma"
    assert xt_action_key(XtCategory.USER, UserAction.SEND_JOKE) == "u#sj"
    assert xt_action_key(XtCategory.USER, UserAction.SEND_STAGE_LINE) == "u#sl"
    assert xt_action_key(XtCategory.USER, UserAction.SEND_TOUR_GUIDE) == "u#sg"
    assert xt_action_key(XtCategory.USER, UserAction.FOLLOW_PATH) == "u#followpath"

    assert user_router.resolve_action(UserAction.SEND_MASCOT_MESSAGE) == "u#sma"
    assert user_router.resolve_action(UserAction.FOLLOW_PATH) == "u#followpath"

    assert body_from_packet(
        SendMascotMessageBody,
        decode_packet("%xt%u%sma%1%42%"),
    ) == SendMascotMessageBody(message_id=42)
    assert body_from_packet(
        SendJokeBody,
        decode_packet("%xt%u%sj%1%7%"),
    ) == SendJokeBody(joke_id=7)
    assert body_from_packet(
        SendStageLineBody,
        decode_packet("%xt%u%sl%1%3%"),
    ) == SendStageLineBody(line_id=3)
    assert body_from_packet(
        SendTourGuideBody,
        decode_packet("%xt%u%sg%1%9%"),
    ) == SendTourGuideBody(message_id=9)
    assert body_from_packet(
        FollowPathBody,
        decode_packet("%xt%u%followpath%1%5%"),
    ) == FollowPathBody(path_id=5)


def test_player_action_router_mounts() -> None:
    router = build_world_router()
    keys = {key for (_phase, key) in router._handlers}  # noqa: SLF001
    assert "u#sma" in keys
    assert "u#sj" in keys
    assert "u#sl" in keys
    assert "u#sg" in keys
    assert "u#followpath" in keys
    # Emote surface already existed on main; still mounted.
    assert "u#se" in keys


@pytest.mark.asyncio
async def test_scripted_speech_and_path_broadcast_as2_and_as3() -> None:
    router = build_world_router()
    for capability in (Capability.AS2, Capability.AS3):
        engine = WorldEngine(world_id="1", capacity=50)
        player = _player(1, capability=capability)
        session = memory_session(f"s-{capability.value}", player)
        session.phase = ConnectionPhase.WORLD
        other = _player(2, capability=capability)
        other_session = memory_session(f"o-{capability.value}", other)
        other_session.phase = ConnectionPhase.WORLD

        await engine.rooms.join(session, 100)
        await engine.rooms.join(other_session, 100)
        session.outbound.clear()
        other_session.outbound.clear()
        deps = HandlerDeps().bind(session, engine)

        ok_joke = await router.dispatch(
            ConnectionPhase.WORLD,
            decode_packet("%xt%u%sj%1%7%"),
            deps,
            session=session,
        )
        assert ok_joke is True
        expected_joke = SendJokePacket(room_id=1, penguin_id=1, joke_id=7).encode()
        assert expected_joke in session.outbound
        assert expected_joke in other_session.outbound

        session.outbound.clear()
        other_session.outbound.clear()
        ok_stage = await router.dispatch(
            ConnectionPhase.WORLD,
            decode_packet("%xt%u%sl%1%3%"),
            deps,
            session=session,
        )
        assert ok_stage is True
        expected_stage = SendStageLinePacket(
            room_id=1, penguin_id=1, line_id=3
        ).encode()
        assert expected_stage in other_session.outbound

        session.outbound.clear()
        other_session.outbound.clear()
        ok_tour = await router.dispatch(
            ConnectionPhase.WORLD,
            decode_packet("%xt%u%sg%1%9%"),
            deps,
            session=session,
        )
        assert ok_tour is True
        expected_tour = SendTourGuidePacket(
            room_id=1, penguin_id=1, message_id=9
        ).encode()
        assert expected_tour in other_session.outbound

        session.outbound.clear()
        other_session.outbound.clear()
        ok_path = await router.dispatch(
            ConnectionPhase.WORLD,
            decode_packet("%xt%u%followpath%1%5%"),
            deps,
            session=session,
        )
        assert ok_path is True
        expected_path = FollowPathPacket(room_id=1, penguin_id=1, path_id=5).encode()
        assert expected_path in other_session.outbound


@pytest.mark.asyncio
async def test_mascot_message_gated_and_broadcast() -> None:
    router = build_world_router()
    engine = WorldEngine(world_id="1", capacity=50)

    regular = _player(1)
    regular_session = memory_session("reg", regular)
    regular_session.phase = ConnectionPhase.WORLD
    mascot = _player(2, moderator=ModeratorLevel.MASCOT)
    mascot_session = memory_session("mas", mascot)
    mascot_session.phase = ConnectionPhase.WORLD
    watcher = _player(3)
    watcher_session = memory_session("watch", watcher)
    watcher_session.phase = ConnectionPhase.WORLD

    await engine.rooms.join(regular_session, 100)
    await engine.rooms.join(mascot_session, 100)
    await engine.rooms.join(watcher_session, 100)
    for s in (regular_session, mascot_session, watcher_session):
        s.outbound.clear()

    ok_denied = await router.dispatch(
        ConnectionPhase.WORLD,
        decode_packet("%xt%u%sma%1%42%"),
        HandlerDeps().bind(regular_session, engine),
        session=regular_session,
    )
    assert ok_denied is True
    assert not any("sma" in line for line in watcher_session.outbound)

    watcher_session.outbound.clear()
    mascot_session.outbound.clear()
    ok = await router.dispatch(
        ConnectionPhase.WORLD,
        decode_packet("%xt%u%sma%1%42%"),
        HandlerDeps().bind(mascot_session, engine),
        session=mascot_session,
    )
    assert ok is True
    expected = SendMascotMessagePacket(
        room_id=1, penguin_id=2, message_id=42
    ).encode()
    assert expected in mascot_session.outbound
    assert expected in watcher_session.outbound


@pytest.mark.asyncio
async def test_player_actions_noop_when_not_in_room() -> None:
    engine = WorldEngine(world_id="1", capacity=50)
    session = memory_session("s", _player(1, moderator=ModeratorLevel.MASCOT))
    assert await engine.rooms.send_mascot_message(session, 1) == []
    assert await engine.rooms.send_joke(session, 1) == []
    assert await engine.rooms.send_stage_line(session, 1) == []
    assert await engine.rooms.send_tour_guide(session, 1) == []
    assert await engine.rooms.follow_path(session, 1) == []
