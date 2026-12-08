"""Igloo furniture XT handlers: ``g#gf`` / ``g#gii`` / ``g#af`` / ``g#ur`` / ``g#gm``."""

from __future__ import annotations

import pytest

from timesio.content.definitions import FurnitureTypeDefinition
from timesio.domain.economy import EconomyService, MemoryEconomyStore
from timesio.domain.furniture import FurniturePlacement, FurnitureService, MemoryFurnitureStore
from timesio.domain.player import PlayerRuntime
from timesio.domain.session import memory_session
from timesio.domain.world import WorldEngine
from timesio.enums import (
    Capability,
    ConnectionPhase,
    IglooAction,
    IglooPlaceType,
    XtCategory,
    xt_action_key,
)
from timesio.errors import WireError
from timesio.protocol.adapters.furniture import (
    as3_furniture_inventory_string,
    furniture_layout_string,
    legacy_igloo_details_string,
    owned_furniture_string,
    parse_furniture_args,
    placement_token,
)
from timesio.protocol.codec import decode_packet
from timesio.protocol.handlers import (
    AddFurnitureBody,
    GetIglooDetailsBody,
    build_world_router,
    igloo_router,
)
from timesio.protocol.packets import (
    AddFurniturePacket,
    GetFurniturePacket,
    GetIglooDetailsPacket,
    GetIglooInventoryPacket,
)
from timesio.protocol.router import HandlerDeps, body_from_packet


def _player(pid: int, **kwargs: object) -> PlayerRuntime:
    return PlayerRuntime(penguin_id=pid, nickname=f"p{pid}", **kwargs)  # type: ignore[arg-type]


def _engine_with_catalog(*, coins: int = 500) -> WorldEngine:
    furniture = FurnitureService(store=MemoryFurnitureStore())
    furniture.bind_catalog(
        {
            10: FurnitureTypeDefinition(id=10, name="Chair", cost=100, max_quantity=10),
            20: FurnitureTypeDefinition(id=20, name="Table", cost=200, max_quantity=2),
        }
    )
    economy = EconomyService(store=MemoryEconomyStore(balances={1: coins, 2: coins}))
    return WorldEngine(
        world_id="1",
        capacity=50,
        furniture=furniture,
        economy=economy,
    )


def test_igloo_action_keys_and_bodies() -> None:
    assert xt_action_key(XtCategory.IGLOO, IglooAction.GET_FURNITURE) == "g#gf"
    assert xt_action_key(XtCategory.IGLOO, IglooAction.GET_IGLOO_INVENTORY) == "g#gii"
    assert xt_action_key(XtCategory.IGLOO, IglooAction.ADD_FURNITURE) == "g#af"
    assert xt_action_key(XtCategory.IGLOO, IglooAction.UPDATE_FURNITURE) == "g#ur"
    assert xt_action_key(XtCategory.IGLOO, IglooAction.GET_IGLOO_DETAILS) == "g#gm"

    af = decode_packet("%xt%g%af%100%10%")
    body = body_from_packet(AddFurnitureBody, af)
    assert isinstance(body, AddFurnitureBody)
    assert body.furniture_type_id == 10

    gm = decode_packet("%xt%g%gm%100%42%")
    gm_body = body_from_packet(GetIglooDetailsBody, gm)
    assert gm_body.owner_id == 42


def test_furniture_packets_and_adapters_encode() -> None:
    assert owned_furniture_string([]) == ""
    assert placement_token(FurniturePlacement(10, 1, 2, 3, 4)) == "10|1|2|3|4"
    assert parse_furniture_args(("10|1|2|3|4", "20|0|0|0|0")) == [
        FurniturePlacement(10, 1, 2, 3, 4),
        FurniturePlacement(20, 0, 0, 0, 0),
    ]
    assert parse_furniture_args(("10|1|2|3|4,20|5|6|0|1",)) == [
        FurniturePlacement(10, 1, 2, 3, 4),
        FurniturePlacement(20, 5, 6, 0, 1),
    ]
    assert parse_furniture_args(("",)) == []
    assert parse_furniture_args(("bad",)) is None

    assert GetFurniturePacket(furniture="10|2%20|1", room_id=5).encode() == "%xt%gf%5%10|2%20|1%"
    assert (
        AddFurniturePacket(furniture_type_id=10, coins=400, room_id=1).encode()
        == "%xt%af%1%10%400%"
    )
    assert (
        GetIglooInventoryPacket(furniture="10|0000000000|1", room_id=2).encode()
        == "%xt%gii%2%10|0000000000|1%%%%"
    )
    assert (
        GetIglooDetailsPacket(owner_id=7, details="1%0%0%10|1|2|0|0", room_id=3).encode()
        == "%xt%gm%3%7%1%0%0%10|1|2|0|0%"
    )


@pytest.mark.asyncio
async def test_get_furniture_and_buy() -> None:
    engine = _engine_with_catalog()
    assert engine.furniture is not None
    player = _player(1)
    session = memory_session("s", player)
    await engine.attach_session(session, player)
    session.phase = ConnectionPhase.WORLD
    router = build_world_router()
    deps = HandlerDeps().bind(session, engine)

    ok = await router.dispatch(
        ConnectionPhase.WORLD,
        decode_packet("%xt%g%gf%-1%"),
        deps,
        session=session,
    )
    assert ok
    assert session.outbound[-1] == GetFurniturePacket(furniture="", room_id=-1).encode()

    ok = await router.dispatch(
        ConnectionPhase.WORLD,
        decode_packet("%xt%g%af%-1%10%"),
        deps,
        session=session,
    )
    assert ok
    assert (
        session.outbound[-1]
        == AddFurniturePacket(furniture_type_id=10, coins=400, room_id=-1).encode()
    )

    session.outbound.clear()
    ok = await router.dispatch(
        ConnectionPhase.WORLD,
        decode_packet("%xt%g%gf%-1%"),
        deps,
        session=session,
    )
    assert ok
    assert session.outbound[-1] == GetFurniturePacket(furniture="10|1", room_id=-1).encode()

    session.outbound.clear()
    ok = await router.dispatch(
        ConnectionPhase.WORLD,
        decode_packet("%xt%g%af%-1%999%"),
        deps,
        session=session,
    )
    assert ok
    assert session.outbound[-1] == WireError.ITEM_NOT_FOUND.as_packet().encode()

    session.outbound.clear()
    engine.economy = EconomyService(store=MemoryEconomyStore(balances={1: 0}))
    ok = await router.dispatch(
        ConnectionPhase.WORLD,
        decode_packet("%xt%g%af%-1%10%"),
        deps,
        session=session,
    )
    assert ok
    assert session.outbound[-1] == WireError.INSUFFICIENT_FUNDS.as_packet().encode()


@pytest.mark.asyncio
async def test_as3_inventory_and_gm_details() -> None:
    engine = _engine_with_catalog()
    assert engine.furniture is not None
    await engine.furniture.buy(1, 10)
    player = _player(1, capability=Capability.AS3)
    session = memory_session("s", player)
    await engine.attach_session(session, player)
    session.phase = ConnectionPhase.WORLD
    router = build_world_router()
    deps = HandlerDeps().bind(session, engine)

    ok = await router.dispatch(
        ConnectionPhase.WORLD,
        decode_packet("%xt%g%gii%-1%"),
        deps,
        session=session,
    )
    assert ok
    rows = await engine.furniture.list_owned(1)
    assert (
        session.outbound[-1]
        == GetIglooInventoryPacket(
            furniture=as3_furniture_inventory_string(rows),
            room_id=-1,
        ).encode()
    )

    session.outbound.clear()
    await engine.furniture.place(1, FurniturePlacement(10, 4, 5, 1, 0))
    ok = await router.dispatch(
        ConnectionPhase.WORLD,
        decode_packet("%xt%g%gm%-1%1%"),
        deps,
        session=session,
    )
    assert ok
    home = await engine.furniture.get_home(1)
    # AS3 uses active string; owner details include layout.
    assert "10|4|5|1|0" in session.outbound[-1]
    assert session.outbound[-1].startswith("%xt%gm%-1%1%")

    player_as2 = _player(2, capability=Capability.AS2)
    session2 = memory_session("s2", player_as2)
    await engine.attach_session(session2, player_as2)
    session2.phase = ConnectionPhase.WORLD
    await engine.furniture.ensure_home(2)
    ok = await router.dispatch(
        ConnectionPhase.WORLD,
        decode_packet("%xt%g%gm%-1%2%"),
        HandlerDeps().bind(session2, engine),
        session=session2,
    )
    assert ok
    home2 = await engine.furniture.get_home(2)
    assert (
        session2.outbound[-1]
        == GetIglooDetailsPacket(
            owner_id=2,
            details=legacy_igloo_details_string(home2),
            room_id=-1,
        ).encode()
    )
    assert home is not None


@pytest.mark.asyncio
async def test_update_furniture_place_move_remove_via_ur() -> None:
    engine = _engine_with_catalog()
    assert engine.furniture is not None
    assert engine.igloos is not None
    await engine.furniture.buy(1, 10)
    await engine.furniture.buy(1, 10)
    await engine.furniture.buy(1, 20)

    player = _player(1)
    session = memory_session("s", player)
    await engine.attach_session(session, player)
    await engine.igloos.join_player(session, 1, IglooPlaceType.IGLOO, nickname="p1")
    session.phase = ConnectionPhase.WORLD
    router = build_world_router()
    deps = HandlerDeps().bind(session, engine)

    # Place two items via full layout replace.
    ok = await router.dispatch(
        ConnectionPhase.WORLD,
        decode_packet("%xt%g%ur%1001%10|10|20|0|0%20|30|40|1|0%"),
        deps,
        session=session,
    )
    assert ok
    placements = await engine.furniture.list_placements(1)
    assert placements == [
        FurniturePlacement(10, 10, 20, 0, 0),
        FurniturePlacement(20, 30, 40, 1, 0),
    ]

    # Move: rewrite layout with new coords for first item.
    ok = await router.dispatch(
        ConnectionPhase.WORLD,
        decode_packet("%xt%g%ur%1001%10|50|60|2|1%20|30|40|1|0%"),
        deps,
        session=session,
    )
    assert ok
    placements = await engine.furniture.list_placements(1)
    assert placements[0] == FurniturePlacement(10, 50, 60, 2, 1)

    # Remove: omit first item (keep only table).
    ok = await router.dispatch(
        ConnectionPhase.WORLD,
        decode_packet("%xt%g%ur%1001%20|30|40|1|0%"),
        deps,
        session=session,
    )
    assert ok
    placements = await engine.furniture.list_placements(1)
    assert placements == [FurniturePlacement(20, 30, 40, 1, 0)]
    assert furniture_layout_string(placements) == "20|30|40|1|0"

    # Clear all.
    ok = await router.dispatch(
        ConnectionPhase.WORLD,
        decode_packet("%xt%g%ur%1001%"),
        deps,
        session=session,
    )
    assert ok
    assert await engine.furniture.list_placements(1) == []


@pytest.mark.asyncio
async def test_update_furniture_requires_own_igloo() -> None:
    engine = _engine_with_catalog()
    assert engine.furniture is not None
    await engine.furniture.buy(1, 10)
    player = _player(1)
    session = memory_session("s", player)
    await engine.attach_session(session, player)
    await engine.rooms.join(session, 100)
    session.phase = ConnectionPhase.WORLD

    ok = await build_world_router().dispatch(
        ConnectionPhase.WORLD,
        decode_packet("%xt%g%ur%1%10|1|2|0|0%"),
        HandlerDeps().bind(session, engine),
        session=session,
    )
    assert ok
    assert await engine.furniture.list_placements(1) == []


@pytest.mark.asyncio
async def test_igloo_router_mounted_on_world() -> None:
    assert igloo_router.prefix is XtCategory.IGLOO
    world = build_world_router()
    engine = _engine_with_catalog()
    player = _player(1)
    session = memory_session("s", player)
    await engine.attach_session(session, player)
    session.phase = ConnectionPhase.WORLD
    ok = await world.dispatch(
        ConnectionPhase.WORLD,
        decode_packet("%xt%g%gf%-1%"),
        HandlerDeps().bind(session, engine),
        session=session,
    )
    assert ok
