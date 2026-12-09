"""Solo mini-game XT handlers (`j#jg` / `z#zo` / `z#lz`) — AS2 + AS3."""

from __future__ import annotations

import pytest

from timesio.domain.player import PlayerRuntime
from timesio.domain.session import memory_session
from timesio.domain.world import WorldEngine
from timesio.enums import (
    Capability,
    ConnectionPhase,
    JoinAction,
    WaddleAction,
    XtCategory,
    xt_action_key,
)
from timesio.protocol.codec import decode_packet
from timesio.protocol.handlers import (
    GameOverBody,
    JoinArcadeGameBody,
    build_world_router,
)
from timesio.protocol.packets import DualXtPacket, GameOverPacket
from timesio.protocol.router import HandlerDeps, body_from_packet


def _player(pid: int, **kwargs: object) -> PlayerRuntime:
    kwargs.setdefault("nickname", f"p{pid}")
    return PlayerRuntime(penguin_id=pid, **kwargs)  # type: ignore[arg-type]


def test_mini_game_action_keys_and_bodies() -> None:
    assert xt_action_key(XtCategory.JOIN, JoinAction.JOIN_GAME) == "j#jg"
    assert xt_action_key(XtCategory.WADDLE, WaddleAction.GAME_OVER) == "z#zo"
    assert xt_action_key(XtCategory.WADDLE, WaddleAction.LEAVE_GAME) == "z#lz"
    assert JoinAction.JOIN_GAME.value == "jg"
    assert WaddleAction.LEAVE_GAME.value == "lz"

    body = body_from_packet(
        JoinArcadeGameBody,
        decode_packet("%xt%j%jg%-1%905%"),
    )
    assert isinstance(body, JoinArcadeGameBody)
    assert body.room_ext_id == 905

    over = body_from_packet(
        GameOverBody,
        decode_packet("%xt%z%zo%-1%80%"),
    )
    assert isinstance(over, GameOverBody)
    assert over.score == 80


@pytest.mark.asyncio
@pytest.mark.parametrize("capability", [Capability.AS2, Capability.AS3])
async def test_join_score_leave_surface_as2_as3(capability: Capability) -> None:
    engine = WorldEngine(world_id="1", capacity=50)
    router = build_world_router()
    session = memory_session("a", _player(1, capability=capability))
    session.phase = ConnectionPhase.WORLD
    await engine.rooms.join(session, 100)
    session.outbound.clear()
    deps = HandlerDeps().bind(session, engine)

    join_pkt = decode_packet(
        DualXtPacket(
            category=XtCategory.JOIN,
            handler=JoinAction.JOIN_GAME,
            room_id=-1,
            args=(905,),
        ).encode()
    )
    await router.dispatch(ConnectionPhase.WORLD, join_pkt, deps)
    assert session.player is not None
    assert session.player.playing is True
    assert engine.rooms.room_of(1) is engine.rooms.get_by_ext(905)
    assert any(p.startswith("%xt%jr%") for p in session.outbound)

    session.outbound.clear()
    zo_pkt = decode_packet(
        DualXtPacket(
            category=XtCategory.WADDLE,
            handler=WaddleAction.GAME_OVER,
            room_id=-1,
            args=(42,),
        ).encode()
    )
    await router.dispatch(ConnectionPhase.WORLD, zo_pkt, deps)
    assert (
        GameOverPacket(
            room_id=905,
            coins=4,
            recent_stamp_ids="",
            stamps_collected=0,
            stamps_total=12,
            total_stamps=0,
        ).encode()
        in session.outbound
    )
    assert engine.economy is not None
    assert await engine.economy.balance(1) == 4

    session.outbound.clear()
    lz_pkt = decode_packet(
        DualXtPacket(
            category=XtCategory.WADDLE,
            handler=WaddleAction.LEAVE_GAME,
            room_id=-1,
            args=(),
        ).encode()
    )
    await router.dispatch(ConnectionPhase.WORLD, lz_pkt, deps)
    assert session.player.playing is False
    assert engine.rooms.room_of(1) is engine.rooms.get_by_ext(100)
    assert engine.games is not None
    assert engine.games.session_of(1) is None


@pytest.mark.asyncio
async def test_game_over_ignored_while_in_waddle_match() -> None:
    engine = WorldEngine(world_id="1", capacity=50)
    router = build_world_router()
    assert engine.matches is not None
    a = memory_session("a", _player(1))
    b = memory_session("b", _player(2))
    a.phase = ConnectionPhase.WORLD
    await engine.rooms.join(a, 100)
    await engine.rooms.join(b, 100)
    await engine.matches.join_waddle(a, 1)
    await engine.matches.join_waddle(b, 1)
    a.outbound.clear()
    deps = HandlerDeps().bind(a, engine)

    zo_pkt = decode_packet("%xt%z%zo%-1%999%")
    await router.dispatch(ConnectionPhase.WORLD, zo_pkt, deps)
    assert not any(p.startswith("%xt%zo%") for p in a.outbound)
    assert engine.economy is not None
    assert await engine.economy.balance(1) == 0


@pytest.mark.asyncio
@pytest.mark.parametrize("capability", [Capability.AS2, Capability.AS3])
async def test_bean_counters_join_score_divide_as2_as3(capability: Capability) -> None:
    engine = WorldEngine(world_id="1", capacity=50)
    router = build_world_router()
    session = memory_session("a", _player(1, capability=capability))
    session.phase = ConnectionPhase.WORLD
    await engine.rooms.join(session, 100)
    session.outbound.clear()
    deps = HandlerDeps().bind(session, engine)

    await router.dispatch(
        ConnectionPhase.WORLD,
        decode_packet(
            DualXtPacket(
                category=XtCategory.JOIN,
                handler=JoinAction.JOIN_GAME,
                room_id=-1,
                args=(901,),
            ).encode()
        ),
        deps,
    )
    assert session.player is not None
    assert session.player.playing is True
    assert engine.rooms.room_of(1) is engine.rooms.get_by_ext(901)

    session.outbound.clear()
    await router.dispatch(
        ConnectionPhase.WORLD,
        decode_packet(
            DualXtPacket(
                category=XtCategory.WADDLE,
                handler=WaddleAction.GAME_OVER,
                room_id=-1,
                args=(55,),
            ).encode()
        ),
        deps,
    )
    assert (
        GameOverPacket(
            room_id=901,
            coins=6,
            recent_stamp_ids="",
            stamps_collected=0,
            stamps_total=0,
            total_stamps=0,
        ).encode()
        in session.outbound
    )
    assert engine.economy is not None
    assert await engine.economy.balance(1) == 6


@pytest.mark.asyncio
@pytest.mark.parametrize("capability", [Capability.AS2, Capability.AS3])
async def test_thin_ice_join_score_divide_as2_as3(capability: Capability) -> None:
    engine = WorldEngine(world_id="1", capacity=50)
    router = build_world_router()
    session = memory_session("a", _player(1, capability=capability))
    session.phase = ConnectionPhase.WORLD
    await engine.rooms.join(session, 100)
    session.outbound.clear()
    deps = HandlerDeps().bind(session, engine)

    await router.dispatch(
        ConnectionPhase.WORLD,
        decode_packet(
            DualXtPacket(
                category=XtCategory.JOIN,
                handler=JoinAction.JOIN_GAME,
                room_id=-1,
                args=(909,),
            ).encode()
        ),
        deps,
    )
    assert session.player is not None
    assert session.player.playing is True
    assert engine.rooms.room_of(1) is engine.rooms.get_by_ext(909)

    session.outbound.clear()
    await router.dispatch(
        ConnectionPhase.WORLD,
        decode_packet(
            DualXtPacket(
                category=XtCategory.WADDLE,
                handler=WaddleAction.GAME_OVER,
                room_id=-1,
                args=(55,),
            ).encode()
        ),
        deps,
    )
    assert (
        GameOverPacket(
            room_id=909,
            coins=6,
            recent_stamp_ids="",
            stamps_collected=0,
            stamps_total=9,
            total_stamps=0,
        ).encode()
        in session.outbound
    )
    assert engine.economy is not None
    assert await engine.economy.balance(1) == 6


@pytest.mark.asyncio
@pytest.mark.parametrize("capability", [Capability.AS2, Capability.AS3])
async def test_jet_pack_join_score_divide_stamp_zo_as2_as3(
    capability: Capability,
) -> None:
    engine = WorldEngine(world_id="1", capacity=50)
    router = build_world_router()
    session = memory_session("a", _player(1, capability=capability))
    session.phase = ConnectionPhase.WORLD
    await engine.rooms.join(session, 100)
    session.outbound.clear()
    deps = HandlerDeps().bind(session, engine)

    await router.dispatch(
        ConnectionPhase.WORLD,
        decode_packet(
            DualXtPacket(
                category=XtCategory.JOIN,
                handler=JoinAction.JOIN_GAME,
                room_id=-1,
                args=(906,),
            ).encode()
        ),
        deps,
    )
    assert session.player is not None
    assert session.player.playing is True
    assert engine.rooms.room_of(1) is engine.rooms.get_by_ext(906)

    session.outbound.clear()
    await router.dispatch(
        ConnectionPhase.WORLD,
        decode_packet(
            DualXtPacket(
                category=XtCategory.WADDLE,
                handler=WaddleAction.GAME_OVER,
                room_id=-1,
                args=(42,),
            ).encode()
        ),
        deps,
    )
    expected = GameOverPacket(
        room_id=906,
        coins=4,
        recent_stamp_ids="",
        stamps_collected=0,
        stamps_total=18,
        total_stamps=0,
    )
    assert expected.encode() in session.outbound
    assert engine.economy is not None
    assert await engine.economy.balance(1) == 4


@pytest.mark.asyncio
@pytest.mark.parametrize("capability", [Capability.AS2, Capability.AS3])
@pytest.mark.parametrize(
    ("room_ext_id", "score", "coins"),
    [
        (912, 50, 50),  # Catchin' Waves — raw
        (916, 33, 33),  # Aqua Grabber — raw
        (917, 40, 40),  # Paint By Letters book 1 — raw
        (918, 22, 22),  # Paint By Letters book 2 — raw
        (919, 28, 28),  # Paint By Letters book 3 — raw
        (952, 70, 70),  # Dance Contest — raw
        (950, 45, 45),  # System Defender arcade — raw (medals stay f#epfgrantreward)
    ],
)
async def test_waves_aqua_join_score_raw_as2_as3(
    capability: Capability,
    room_ext_id: int,
    score: int,
    coins: int,
) -> None:
    engine = WorldEngine(world_id="1", capacity=50)
    router = build_world_router()
    session = memory_session("a", _player(1, capability=capability))
    session.phase = ConnectionPhase.WORLD
    await engine.rooms.join(session, 100)
    session.outbound.clear()
    deps = HandlerDeps().bind(session, engine)

    await router.dispatch(
        ConnectionPhase.WORLD,
        decode_packet(
            DualXtPacket(
                category=XtCategory.JOIN,
                handler=JoinAction.JOIN_GAME,
                room_id=-1,
                args=(room_ext_id,),
            ).encode()
        ),
        deps,
    )
    assert session.player is not None
    assert session.player.playing is True
    assert engine.rooms.room_of(1) is engine.rooms.get_by_ext(room_ext_id)

    session.outbound.clear()
    await router.dispatch(
        ConnectionPhase.WORLD,
        decode_packet(
            DualXtPacket(
                category=XtCategory.WADDLE,
                handler=WaddleAction.GAME_OVER,
                room_id=-1,
                args=(score,),
            ).encode()
        ),
        deps,
    )
    assert GameOverPacket(room_id=room_ext_id, coins=coins).encode() in session.outbound
    assert engine.economy is not None
    assert await engine.economy.balance(1) == coins


@pytest.mark.asyncio
@pytest.mark.parametrize("capability", [Capability.AS2, Capability.AS3])
@pytest.mark.parametrize(
    ("room_ext_id", "score", "coins"),
    [
        (955, 80, 8),  # Puffle Launch
        (959, 35, 4),  # Smoothie Smash
        (956, 60, 6),  # Bits & Bolts
        (957, 25, 2),  # Pufflescape
    ],
)
async def test_launch_smoothie_join_score_divide_as2_as3(
    capability: Capability,
    room_ext_id: int,
    score: int,
    coins: int,
) -> None:
    engine = WorldEngine(world_id="1", capacity=50)
    router = build_world_router()
    session = memory_session("a", _player(1, capability=capability))
    session.phase = ConnectionPhase.WORLD
    await engine.rooms.join(session, 100)
    session.outbound.clear()
    deps = HandlerDeps().bind(session, engine)

    await router.dispatch(
        ConnectionPhase.WORLD,
        decode_packet(
            DualXtPacket(
                category=XtCategory.JOIN,
                handler=JoinAction.JOIN_GAME,
                room_id=-1,
                args=(room_ext_id,),
            ).encode()
        ),
        deps,
    )
    assert session.player is not None
    assert session.player.playing is True
    assert engine.rooms.room_of(1) is engine.rooms.get_by_ext(room_ext_id)

    session.outbound.clear()
    await router.dispatch(
        ConnectionPhase.WORLD,
        decode_packet(
            DualXtPacket(
                category=XtCategory.WADDLE,
                handler=WaddleAction.GAME_OVER,
                room_id=-1,
                args=(score,),
            ).encode()
        ),
        deps,
    )
    assert GameOverPacket(room_id=room_ext_id, coins=coins).encode() in session.outbound
    assert engine.economy is not None
    assert await engine.economy.balance(1) == coins


@pytest.mark.asyncio
@pytest.mark.parametrize("capability", [Capability.AS2, Capability.AS3])
async def test_dj3k_join_score_divide_as2_as3(capability: Capability) -> None:
    engine = WorldEngine(world_id="1", capacity=50)
    router = build_world_router()
    session = memory_session("a", _player(1, capability=capability))
    session.phase = ConnectionPhase.WORLD
    await engine.rooms.join(session, 100)
    session.outbound.clear()
    deps = HandlerDeps().bind(session, engine)

    await router.dispatch(
        ConnectionPhase.WORLD,
        decode_packet(
            DualXtPacket(
                category=XtCategory.JOIN,
                handler=JoinAction.JOIN_GAME,
                room_id=-1,
                args=(926,),
            ).encode()
        ),
        deps,
    )
    assert session.player is not None
    assert session.player.playing is True
    assert engine.rooms.room_of(1) is engine.rooms.get_by_ext(926)

    session.outbound.clear()
    await router.dispatch(
        ConnectionPhase.WORLD,
        decode_packet(
            DualXtPacket(
                category=XtCategory.WADDLE,
                handler=WaddleAction.GAME_OVER,
                room_id=-1,
                args=(47,),
            ).encode()
        ),
        deps,
    )
    assert GameOverPacket(room_id=926, coins=5).encode() in session.outbound
    assert engine.economy is not None
    assert await engine.economy.balance(1) == 5


@pytest.mark.asyncio
async def test_unknown_jg_sends_wrong_type() -> None:
    engine = WorldEngine(world_id="1", capacity=50)
    router = build_world_router()
    session = memory_session("a", _player(1))
    session.phase = ConnectionPhase.WORLD
    await engine.rooms.join(session, 100)
    session.outbound.clear()
    deps = HandlerDeps().bind(session, engine)

    await router.dispatch(
        ConnectionPhase.WORLD,
        decode_packet("%xt%j%jg%-1%777%"),
        deps,
    )
    assert any(p.startswith("%xt%e%") and p.endswith("%213%") for p in session.outbound)
