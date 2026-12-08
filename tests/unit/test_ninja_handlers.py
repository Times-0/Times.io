"""Ninja / Sensei entry XT handlers (`ni#`) — AS2 + AS3 stubs."""

from __future__ import annotations

import pytest

from timesio.domain.ninja import (
    FIRE_LEVELS,
    NINJA_BELT_LEVELS,
    SNOW_LEVELS,
    WATER_LEVELS,
    MemoryNinjaStore,
    NinjaProgressState,
    NinjaService,
)
from timesio.domain.player import PlayerRuntime
from timesio.domain.session import memory_session
from timesio.domain.world import WorldEngine
from timesio.enums import (
    Capability,
    ConnectionPhase,
    NinjaAction,
    XtCategory,
    xt_action_key,
)
from timesio.protocol.codec import decode_packet
from timesio.protocol.handlers import GetNinjaRanksBody, build_world_router, ninja_router
from timesio.protocol.packets import (
    GetFireLevelPacket,
    GetNinjaCardsPacket,
    GetNinjaLevelPacket,
    GetNinjaRanksPacket,
    GetSnowLevelPacket,
    GetWaterLevelPacket,
)
from timesio.protocol.router import HandlerDeps, body_from_packet


def _player(pid: int, **kwargs: object) -> PlayerRuntime:
    kwargs.setdefault("nickname", f"p{pid}")
    return PlayerRuntime(penguin_id=pid, **kwargs)  # type: ignore[arg-type]


def _engine() -> WorldEngine:
    store = MemoryNinjaStore()
    service = NinjaService(store=store)
    return WorldEngine(world_id="1", capacity=50, ninja=service)


async def _seed(engine: WorldEngine) -> None:
    assert engine.ninja is not None
    await engine.ninja.save_progress(
        NinjaProgressState(
            penguin_id=1,
            rank=4,
            progress=55,
            fire_rank=2,
            fire_progress=40,
            water_rank=1,
            water_progress=10,
            snow_rank=3,
            snow_progress=7,
        )
    )
    await engine.ninja.set_card(1, 15, 2)
    await engine.ninja.set_card(1, 23, 1)


def test_ninja_action_keys_and_bodies() -> None:
    assert xt_action_key(XtCategory.NINJA, NinjaAction.GET_NINJA_RANKS) == "ni#gnr"
    assert xt_action_key(XtCategory.NINJA, NinjaAction.GET_NINJA_LEVEL) == "ni#gnl"
    assert xt_action_key(XtCategory.NINJA, NinjaAction.GET_CARDS) == "ni#gcd"
    assert xt_action_key(XtCategory.NINJA, NinjaAction.GET_FIRE_LEVEL) == "ni#gfl"
    assert xt_action_key(XtCategory.NINJA, NinjaAction.GET_WATER_LEVEL) == "ni#gwl"
    assert xt_action_key(XtCategory.NINJA, NinjaAction.GET_SNOW_LEVEL) == "ni#gsl"
    # Ignore still owns n# — must not collide with ninja ni#.
    assert XtCategory.IGNORE is not XtCategory.NINJA
    assert XtCategory.IGNORE.value == "n"
    assert XtCategory.NINJA.value == "ni"

    body = body_from_packet(GetNinjaRanksBody, decode_packet("%xt%ni%gnr%-1%7%"))
    assert isinstance(body, GetNinjaRanksBody)
    assert body.penguin_id == 7


def test_ninja_packets_encode() -> None:
    assert GetNinjaRanksPacket(penguin_id=7).encode() == "%xt%gnr%-1%7%0%0%0%0%"
    assert (
        GetNinjaRanksPacket(
            penguin_id=7,
            belt_rank=4,
            fire_rank=2,
            water_rank=1,
            snow_rank=3,
            room_id=5,
        ).encode()
        == "%xt%gnr%5%7%4%2%1%3%"
    )
    assert GetNinjaLevelPacket(belt_rank=4, progress_percent=55).encode() == (
        f"%xt%gnl%-1%4%55%{NINJA_BELT_LEVELS}%"
    )
    assert GetNinjaCardsPacket().encode() == "%xt%gcd%-1%%"
    assert GetNinjaCardsPacket(cards="15,2|23,1", room_id=1).encode() == (
        "%xt%gcd%1%15,2|23,1%"
    )
    assert GetFireLevelPacket(fire_rank=2, progress_percent=40).encode() == (
        f"%xt%gfl%-1%2%40%{FIRE_LEVELS}%"
    )
    assert GetWaterLevelPacket(water_rank=1, progress_percent=10).encode() == (
        f"%xt%gwl%-1%1%10%{WATER_LEVELS}%"
    )
    assert GetSnowLevelPacket(snow_rank=3, snow_progress=7).encode() == (
        f"%xt%gsl%-1%3%7%{SNOW_LEVELS}%"
    )


def test_ninja_router_mounts_on_world_router() -> None:
    router = build_world_router()
    assert ninja_router.prefix is XtCategory.NINJA
    keys = {key for (_phase, key) in router._handlers}  # noqa: SLF001
    assert "ni#gnr" in keys
    assert "ni#gnl" in keys
    assert "ni#gcd" in keys
    assert "ni#gfl" in keys
    assert "ni#gwl" in keys
    assert "ni#gsl" in keys
    assert "n#gn" in keys  # ignore remains mounted under n#


@pytest.mark.asyncio
async def test_sensei_entry_surface_as2_as3() -> None:
    for capability in (Capability.AS2, Capability.AS3):
        engine = _engine()
        await _seed(engine)
        player = _player(1, capability=capability, ninja_rank=0)
        session = memory_session(f"s-{capability.value}", player)
        await engine.attach_session(session, player)
        session.phase = ConnectionPhase.WORLD
        router = build_world_router()
        deps = HandlerDeps().bind(session, engine)

        ok = await router.dispatch(
            ConnectionPhase.WORLD,
            decode_packet("%xt%ni%gnr%-1%1%"),
            deps,
            session=session,
        )
        assert ok
        assert session.outbound[-1] == GetNinjaRanksPacket(
            penguin_id=1,
            belt_rank=4,
            fire_rank=2,
            water_rank=1,
            snow_rank=3,
            room_id=-1,
        ).encode()

        session.outbound.clear()
        ok = await router.dispatch(
            ConnectionPhase.WORLD,
            decode_packet("%xt%ni%gnl%-1%"),
            deps,
            session=session,
        )
        assert ok
        assert player.ninja_rank == 4
        assert session.outbound[-1] == GetNinjaLevelPacket(
            belt_rank=4,
            progress_percent=55,
            max_levels=NINJA_BELT_LEVELS,
            room_id=-1,
        ).encode()

        session.outbound.clear()
        ok = await router.dispatch(
            ConnectionPhase.WORLD,
            decode_packet("%xt%ni%gcd%-1%"),
            deps,
            session=session,
        )
        assert ok
        assert session.outbound[-1] == GetNinjaCardsPacket(
            cards="15,2|23,1",
            room_id=-1,
        ).encode()

        session.outbound.clear()
        ok = await router.dispatch(
            ConnectionPhase.WORLD,
            decode_packet("%xt%ni%gfl%-1%"),
            deps,
            session=session,
        )
        assert ok
        assert session.outbound[-1] == GetFireLevelPacket(
            fire_rank=2,
            progress_percent=40,
            max_levels=FIRE_LEVELS,
            room_id=-1,
        ).encode()

        session.outbound.clear()
        ok = await router.dispatch(
            ConnectionPhase.WORLD,
            decode_packet("%xt%ni%gwl%-1%"),
            deps,
            session=session,
        )
        assert ok
        assert session.outbound[-1] == GetWaterLevelPacket(
            water_rank=1,
            progress_percent=10,
            max_levels=WATER_LEVELS,
            room_id=-1,
        ).encode()

        session.outbound.clear()
        ok = await router.dispatch(
            ConnectionPhase.WORLD,
            decode_packet("%xt%ni%gsl%-1%"),
            deps,
            session=session,
        )
        assert ok
        assert session.outbound[-1] == GetSnowLevelPacket(
            snow_rank=3,
            snow_progress=7,
            max_levels=SNOW_LEVELS,
            room_id=-1,
        ).encode()


@pytest.mark.asyncio
async def test_gnr_unknown_penguin_zeros() -> None:
    engine = _engine()
    player = _player(1, capability=Capability.AS3)
    session = memory_session("s-zero", player)
    await engine.attach_session(session, player)
    session.phase = ConnectionPhase.WORLD
    router = build_world_router()
    deps = HandlerDeps().bind(session, engine)

    ok = await router.dispatch(
        ConnectionPhase.WORLD,
        decode_packet("%xt%ni%gnr%-1%99%"),
        deps,
        session=session,
    )
    assert ok
    assert session.outbound[-1] == GetNinjaRanksPacket(penguin_id=99).encode()


@pytest.mark.asyncio
async def test_gcd_empty_deck() -> None:
    engine = _engine()
    player = _player(1, capability=Capability.AS2)
    session = memory_session("s-empty", player)
    await engine.attach_session(session, player)
    session.phase = ConnectionPhase.WORLD
    router = build_world_router()
    deps = HandlerDeps().bind(session, engine)

    ok = await router.dispatch(
        ConnectionPhase.WORLD,
        decode_packet("%xt%ni%gcd%-1%"),
        deps,
        session=session,
    )
    assert ok
    assert session.outbound[-1] == GetNinjaCardsPacket(cards="", room_id=-1).encode()
