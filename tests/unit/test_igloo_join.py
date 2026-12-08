"""Igloo join spine: ``j#jp`` / ``j#grs`` / ``j#gji`` + IglooService."""

from __future__ import annotations

import json

import pytest

from timesio.domain.igloo import IglooService
from timesio.domain.player import PlayerRuntime
from timesio.domain.session import memory_session
from timesio.domain.world import WorldEngine
from timesio.enums import (
    Capability,
    ConnectionPhase,
    IglooPlaceType,
    IglooPrivacy,
    JoinAction,
    ModeratorLevel,
    XtCategory,
    xt_action_key,
)
from timesio.errors import WireError
from timesio.protocol.adapters.igloo import (
    BACKYARD_EXT_ID_OFFSET,
    IGLOO_EXT_ID_OFFSET,
    backyard_ext_id,
    decode_join_player_args,
    igloo_ext_id,
)
from timesio.protocol.codec import decode_packet
from timesio.protocol.handlers import JoinPlayerBody, build_world_router
from timesio.protocol.packets import GetJoinedIglooPacket, JoinPlayerPacket
from timesio.protocol.router import HandlerDeps, body_from_packet


def _player(pid: int, **kwargs: object) -> PlayerRuntime:
    return PlayerRuntime(penguin_id=pid, nickname=f"p{pid}", **kwargs)  # type: ignore[arg-type]


def test_igloo_ext_id_offsets_and_as2_decode() -> None:
    assert igloo_ext_id(42) == 42 + IGLOO_EXT_ID_OFFSET
    assert backyard_ext_id(42) == 42 + BACKYARD_EXT_ID_OFFSET
    assert decode_join_player_args(1042, None, capability=Capability.AS2) == (
        42,
        IglooPlaceType.IGLOO,
    )
    assert decode_join_player_args(42, "backyard", capability=Capability.AS3) == (
        42,
        IglooPlaceType.BACKYARD,
    )
    assert decode_join_player_args(7, "nope", capability=Capability.AS3) == (
        7,
        IglooPlaceType.IGLOO,
    )


def test_join_player_body_and_packets() -> None:
    pkt = decode_packet("%xt%j%jp%1%42%igloo%")
    body = body_from_packet(JoinPlayerBody, pkt)
    assert isinstance(body, JoinPlayerBody)
    assert body.player_ref == 42
    assert body.place_type == "igloo"

    as2 = decode_packet("%xt%j%jp%1%1042%")
    as2_body = body_from_packet(JoinPlayerBody, as2)
    assert as2_body.player_ref == 1042
    assert as2_body.place_type == "igloo"

    assert (
        JoinPlayerPacket(
            room_id=1042,
            penguin_id=7,
            ext_id=1042,
            place_type=IglooPlaceType.IGLOO,
        ).encode()
        == "%xt%jp%1042%7%1042%igloo%"
    )
    assert (
        GetJoinedIglooPacket(payload='[{"w":"1","r":[],"o":[],"c":[]}]').encode()
        == '%xt%gji%-1%[{"w":"1","r":[],"o":[],"c":[]}]%'
    )
    assert xt_action_key(XtCategory.JOIN, JoinAction.JOIN_PLAYER) == "j#jp"
    assert xt_action_key(XtCategory.JOIN, JoinAction.GET_ROOM_SYNCED) == "j#grs"
    assert xt_action_key(XtCategory.JOIN, JoinAction.GET_JOINED_IGLOO) == "j#gji"


@pytest.mark.asyncio
async def test_join_own_igloo_sends_jp_then_jr() -> None:
    engine = WorldEngine(world_id="1", capacity=50)
    assert engine.igloos is not None
    player = _player(5)
    session = memory_session("s", player)
    await engine.attach_session(session, player)
    await engine.rooms.join(session, 100)

    result = await engine.igloos.join_player(
        session, 5, IglooPlaceType.IGLOO, nickname="p5"
    )
    assert not isinstance(result, WireError)
    assert result is not None
    assert result.room.ext_id == igloo_ext_id(5)
    assert result.room.internal_id == igloo_ext_id(5)
    assert result.room.kind.value == "igloo"
    assert any(p.startswith("%xt%jp%") for p in session.outbound)
    jr_prefix = f"%xt%jr%{igloo_ext_id(5)}%{igloo_ext_id(5)}%"
    assert any(p.startswith(jr_prefix) for p in session.outbound)


@pytest.mark.asyncio
async def test_closed_igloo_access_gates() -> None:
    engine = WorldEngine(world_id="1", capacity=50)
    assert engine.igloos is not None
    owner = _player(10)
    owner_session = memory_session("o", owner)
    await engine.attach_session(owner_session, owner)
    await engine.igloos.join_player(owner_session, 10, IglooPlaceType.IGLOO, nickname="p10")
    engine.igloos.set_privacy(10, IglooPrivacy.PRIVATE)

    stranger = _player(11)
    stranger_session = memory_session("x", stranger)
    await engine.attach_session(stranger_session, stranger)
    await engine.rooms.join(stranger_session, 100)
    before = list(stranger_session.outbound)
    denied = await engine.igloos.join_player(stranger_session, 10, IglooPlaceType.IGLOO)
    assert denied is None
    assert stranger.room_id == engine.rooms.get_by_ext(100).internal_id  # type: ignore[union-attr]
    assert stranger_session.outbound == before

    friend = _player(12, friend_ids={10})
    friend_session = memory_session("f", friend)
    await engine.attach_session(friend_session, friend)
    engine.igloos.set_privacy(10, IglooPrivacy.FRIENDS)
    ok = await engine.igloos.join_player(friend_session, 10, IglooPlaceType.IGLOO)
    assert ok is not None and not isinstance(ok, WireError)

    mod = _player(13, moderator=ModeratorLevel.MODERATOR)
    mod_session = memory_session("m", mod)
    await engine.attach_session(mod_session, mod)
    engine.igloos.set_privacy(10, IglooPrivacy.PRIVATE)
    mod_ok = await engine.igloos.join_player(mod_session, 10, IglooPlaceType.IGLOO)
    assert mod_ok is not None and not isinstance(mod_ok, WireError)


@pytest.mark.asyncio
async def test_backyard_requires_owner_in_igloo() -> None:
    engine = WorldEngine(world_id="1", capacity=50)
    assert engine.igloos is not None
    player = _player(20)
    session = memory_session("s", player)
    await engine.attach_session(session, player)
    await engine.rooms.join(session, 100)

    denied = await engine.igloos.join_player(session, 20, IglooPlaceType.BACKYARD)
    assert denied is None

    await engine.igloos.join_player(session, 20, IglooPlaceType.IGLOO, nickname="p20")
    ok = await engine.igloos.join_player(session, 20, IglooPlaceType.BACKYARD, nickname="p20")
    assert ok is not None and not isinstance(ok, WireError)
    assert ok.room.ext_id == backyard_ext_id(20)
    assert ok.room.igloo_place_type is IglooPlaceType.BACKYARD


@pytest.mark.asyncio
async def test_busy_join_player_returns_200() -> None:
    engine = WorldEngine(world_id="1", capacity=50)
    assert engine.igloos is not None
    player = _player(3, waddling=True)
    session = memory_session("s", player)
    await engine.attach_session(session, player)
    err = await engine.igloos.join_player(session, 3, IglooPlaceType.IGLOO)
    assert err is WireError.BUSY


@pytest.mark.asyncio
async def test_resync_resends_jp_and_jr() -> None:
    engine = WorldEngine(world_id="1", capacity=50)
    assert engine.igloos is not None
    player = _player(8)
    session = memory_session("s", player)
    await engine.attach_session(session, player)
    await engine.igloos.join_player(session, 8, IglooPlaceType.IGLOO, nickname="p8")
    session.outbound.clear()
    messages = await engine.rooms.resync(session)
    assert len(messages) == 2
    assert session.outbound[0].startswith("%xt%jp%")
    assert session.outbound[1].startswith("%xt%jr%")


@pytest.mark.asyncio
async def test_jump_info_payload_online_and_offline() -> None:
    engine = WorldEngine(world_id="w1", capacity=50)
    assert engine.igloos is not None
    a = _player(1, friend_ids={2, 3})
    b = _player(2)
    a_session = memory_session("a", a)
    b_session = memory_session("b", b)
    await engine.attach_session(a_session, a)
    await engine.attach_session(b_session, b)
    await engine.rooms.join(b_session, 110)

    payload = engine.igloos.jump_info_json(a, engine.players)
    data = json.loads(payload)
    assert data == [
        {
            "w": "w1",
            "r": [110],
            "o": [2 + IGLOO_EXT_ID_OFFSET],
            "c": [3 + IGLOO_EXT_ID_OFFSET],
        }
    ]


@pytest.mark.asyncio
async def test_handlers_jp_grs_gji_via_router() -> None:
    engine = WorldEngine(world_id="1", capacity=50)
    player = _player(9, capability=Capability.AS3, friend_ids={9})
    session = memory_session("s", player)
    await engine.attach_session(session, player)
    await engine.rooms.join(session, 100)
    session.phase = ConnectionPhase.WORLD
    session.outbound.clear()

    router = build_world_router()
    deps = HandlerDeps().bind(session, engine)

    ok = await router.dispatch(
        ConnectionPhase.WORLD,
        decode_packet("%xt%j%jp%1%9%igloo%"),
        deps,
        session=session,
    )
    assert ok is True
    assert engine.rooms.room_of(9) is engine.rooms.get_by_ext(igloo_ext_id(9))
    assert any(p.startswith("%xt%jp%") for p in session.outbound)

    session.outbound.clear()
    ok_grs = await router.dispatch(
        ConnectionPhase.WORLD,
        decode_packet("%xt%j%grs%1%"),
        deps,
        session=session,
    )
    assert ok_grs is True
    assert any(p.startswith("%xt%jr%") for p in session.outbound)

    session.outbound.clear()
    ok_gji = await router.dispatch(
        ConnectionPhase.WORLD,
        decode_packet("%xt%j%gji%1%"),
        deps,
        session=session,
    )
    assert ok_gji is True
    assert any(p.startswith("%xt%gji%") for p in session.outbound)


@pytest.mark.asyncio
async def test_as2_handler_subtracts_thousand() -> None:
    engine = WorldEngine(world_id="1", capacity=50)
    player = _player(15, capability=Capability.AS2)
    session = memory_session("s", player)
    await engine.attach_session(session, player)
    session.phase = ConnectionPhase.WORLD

    router = build_world_router()
    deps = HandlerDeps().bind(session, engine)
    ok = await router.dispatch(
        ConnectionPhase.WORLD,
        decode_packet(f"%xt%j%jp%1%{15 + IGLOO_EXT_ID_OFFSET}%"),
        deps,
        session=session,
    )
    assert ok is True
    assert engine.rooms.room_of(15) is engine.rooms.get_by_ext(igloo_ext_id(15))


@pytest.mark.asyncio
async def test_igloo_service_bind_rooms_reindexes() -> None:
    engine = WorldEngine(world_id="1", capacity=50)
    assert engine.igloos is not None
    player = _player(4)
    session = memory_session("s", player)
    await engine.attach_session(session, player)
    await engine.igloos.join_player(session, 4, IglooPlaceType.IGLOO, nickname="p4")
    room = engine.igloos.get(4)
    assert room is not None

    fresh = IglooService(rooms=engine.rooms, world_id="1")
    fresh.bind_rooms(engine.rooms)
    assert fresh.get(4) is room
