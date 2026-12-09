"""AS3 ``g#gii`` floors/igloos/locations slices + ``g#ag`` / ``g#au`` / ``g#aloc``."""

from __future__ import annotations

import pytest

from timesio.content.definitions import (
    FloorDefinition,
    FurnitureTypeDefinition,
    IglooTypeDefinition,
    LocationDefinition,
)
from timesio.domain.economy import EconomyService, MemoryEconomyStore
from timesio.domain.furniture import FurnitureService, MemoryFurnitureStore
from timesio.domain.igloo_inventory import IglooInventoryService, MemoryIglooInventoryStore
from timesio.domain.player import PlayerRuntime
from timesio.domain.session import memory_session
from timesio.domain.world import WorldEngine
from timesio.enums import (
    Capability,
    ConnectionPhase,
    IglooAction,
    XtCategory,
    xt_action_key,
)
from timesio.errors import WireError
from timesio.protocol.adapters.furniture import (
    as3_furniture_inventory_string,
    as3_owned_asset_inventory_string,
)
from timesio.protocol.codec import decode_packet
from timesio.protocol.handlers import (
    AddFloorBody,
    AddIglooTypeBody,
    AddLocationBody,
    build_world_router,
)
from timesio.protocol.packets import (
    AddFloorPacket,
    AddIglooTypePacket,
    AddLocationPacket,
    GetIglooInventoryPacket,
)
from timesio.protocol.router import HandlerDeps, body_from_packet


def _player(pid: int, **kwargs: object) -> PlayerRuntime:
    return PlayerRuntime(penguin_id=pid, nickname=f"p{pid}", **kwargs)  # type: ignore[arg-type]


def _engine(*, coins: int = 500) -> WorldEngine:
    furniture = FurnitureService(store=MemoryFurnitureStore())
    furniture.bind_catalog(
        {10: FurnitureTypeDefinition(id=10, name="Chair", cost=100, max_quantity=10)}
    )
    assets = IglooInventoryService(store=MemoryIglooInventoryStore())
    assets.bind_floors(
        [
            FloorDefinition(id=0, name="Default", cost=0),
            FloorDefinition(id=3, name="Tile", cost=50),
        ]
    )
    assets.bind_igloo_types(
        [
            IglooTypeDefinition(id=1, name="Basic", cost=0),
            IglooTypeDefinition(id=5, name="Deluxe", cost=100),
        ]
    )
    assets.bind_locations(
        [
            LocationDefinition(id=1, name="Default Loc", cost=0),
            LocationDefinition(id=7, name="Beach", cost=75),
        ]
    )
    economy = EconomyService(store=MemoryEconomyStore(balances={1: coins}))
    return WorldEngine(
        world_id="1",
        capacity=50,
        furniture=furniture,
        igloo_inventory=assets,
        economy=economy,
    )


def test_non_furniture_action_keys_and_bodies() -> None:
    assert xt_action_key(XtCategory.IGLOO, IglooAction.ADD_FLOOR) == "g#ag"
    assert xt_action_key(XtCategory.IGLOO, IglooAction.ADD_IGLOO_TYPE) == "g#au"
    assert xt_action_key(XtCategory.IGLOO, IglooAction.ADD_LOCATION) == "g#aloc"

    ag = body_from_packet(AddFloorBody, decode_packet("%xt%g%ag%-1%3%"))
    assert isinstance(ag, AddFloorBody) and ag.floor_id == 3
    au = body_from_packet(AddIglooTypeBody, decode_packet("%xt%g%au%-1%5%"))
    assert isinstance(au, AddIglooTypeBody) and au.igloo_type_id == 5
    aloc = body_from_packet(AddLocationBody, decode_packet("%xt%g%aloc%-1%7%"))
    assert isinstance(aloc, AddLocationBody) and aloc.location_id == 7


def test_non_furniture_packets_encode() -> None:
    assert AddFloorPacket(floor_id=3, coins=450, room_id=1).encode() == "%xt%ag%1%3%450%"
    assert (
        AddIglooTypePacket(igloo_type_id=5, coins=400, room_id=2).encode() == "%xt%au%2%5%400%"
    )
    assert (
        AddLocationPacket(location_id=7, coins=425, room_id=3).encode() == "%xt%aloc%3%7%425%"
    )
    assert as3_owned_asset_inventory_string([3, 9]) == "3|0000000000,9|0000000000"
    assert (
        GetIglooInventoryPacket(
            furniture="10|0000000000|1",
            floors="3|0000000000",
            igloos="5|0000000000",
            locations="7|0000000000",
            room_id=2,
        ).encode()
        == "%xt%gii%2%10|0000000000|1%3|0000000000%5|0000000000%7|0000000000%"
    )


@pytest.mark.asyncio
@pytest.mark.parametrize("capability", [Capability.AS2, Capability.AS3])
async def test_buy_assets_and_gii_slices(capability: Capability) -> None:
    engine = _engine()
    assert engine.furniture is not None
    assert engine.igloo_inventory is not None
    await engine.furniture.buy(1, 10)

    player = _player(1, capability=capability)
    session = memory_session("s", player)
    await engine.attach_session(session, player)
    session.phase = ConnectionPhase.WORLD
    router = build_world_router()
    deps = HandlerDeps().bind(session, engine)

    assert await router.dispatch(
        ConnectionPhase.WORLD, decode_packet("%xt%g%ag%-1%3%"), deps, session=session
    )
    assert session.outbound[-1] == AddFloorPacket(floor_id=3, coins=450, room_id=-1).encode()

    assert await router.dispatch(
        ConnectionPhase.WORLD, decode_packet("%xt%g%au%-1%5%"), deps, session=session
    )
    assert (
        session.outbound[-1]
        == AddIglooTypePacket(igloo_type_id=5, coins=350, room_id=-1).encode()
    )

    assert await router.dispatch(
        ConnectionPhase.WORLD, decode_packet("%xt%g%aloc%-1%7%"), deps, session=session
    )
    assert (
        session.outbound[-1]
        == AddLocationPacket(location_id=7, coins=275, room_id=-1).encode()
    )

    session.outbound.clear()
    assert await router.dispatch(
        ConnectionPhase.WORLD, decode_packet("%xt%g%gii%-1%"), deps, session=session
    )
    furniture = as3_furniture_inventory_string(await engine.furniture.list_owned(1))
    floors = as3_owned_asset_inventory_string(await engine.igloo_inventory.list_floors(1))
    igloos = as3_owned_asset_inventory_string(await engine.igloo_inventory.list_igloo_types(1))
    locations = as3_owned_asset_inventory_string(await engine.igloo_inventory.list_locations(1))
    assert (
        session.outbound[-1]
        == GetIglooInventoryPacket(
            furniture=furniture,
            floors=floors,
            igloos=igloos,
            locations=locations,
            room_id=-1,
        ).encode()
    )
    assert floors == "3|0000000000"
    assert igloos == "5|0000000000"
    assert locations == "7|0000000000"


@pytest.mark.asyncio
async def test_buy_floor_already_owned_and_insufficient_funds() -> None:
    engine = _engine(coins=10)
    player = _player(1, capability=Capability.AS3)
    session = memory_session("s", player)
    await engine.attach_session(session, player)
    session.phase = ConnectionPhase.WORLD
    router = build_world_router()
    deps = HandlerDeps().bind(session, engine)

    assert await router.dispatch(
        ConnectionPhase.WORLD, decode_packet("%xt%g%ag%-1%3%"), deps, session=session
    )
    assert session.outbound[-1] == WireError.INSUFFICIENT_FUNDS.as_packet().encode()

    engine.economy = EconomyService(store=MemoryEconomyStore(balances={1: 500}))
    deps = HandlerDeps().bind(session, engine)
    assert await router.dispatch(
        ConnectionPhase.WORLD, decode_packet("%xt%g%ag%-1%3%"), deps, session=session
    )
    assert session.outbound[-1] == AddFloorPacket(floor_id=3, coins=450, room_id=-1).encode()

    session.outbound.clear()
    assert await router.dispatch(
        ConnectionPhase.WORLD, decode_packet("%xt%g%ag%-1%3%"), deps, session=session
    )
    assert session.outbound[-1] == WireError.ALREADY_OWNED.as_packet().encode()
