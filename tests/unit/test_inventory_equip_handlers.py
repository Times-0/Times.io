"""Inventory + clothing equip XT handlers: ``i#gi`` / ``i#ai`` / ``s#up*``."""

from __future__ import annotations

import pytest

from timesio.content.definitions import ItemDefinition
from timesio.domain.economy import EconomyService, MemoryEconomyStore
from timesio.domain.inventory import InventoryService, MemoryInventoryStore
from timesio.domain.player import PlayerRuntime
from timesio.domain.session import memory_session
from timesio.domain.world import WorldEngine
from timesio.enums import (
    Capability,
    ClothingSlot,
    ConnectionPhase,
    InventoryAction,
    ItemKind,
    SettingAction,
    XtCategory,
    xt_action_key,
)
from timesio.errors import WireError
from timesio.protocol.adapters.inventory import inventory_item_ids, parse_item_id
from timesio.protocol.codec import decode_packet
from timesio.protocol.handlers import (
    AddItemBody,
    EquipItemBody,
    build_world_router,
    inventory_router,
    setting_router,
)
from timesio.protocol.packets import (
    AddItemPacket,
    GetInventoryPacket,
    UpdatePlayerClothingPacket,
)
from timesio.protocol.router import HandlerDeps, body_from_packet


def _player(pid: int, **kwargs: object) -> PlayerRuntime:
    return PlayerRuntime(penguin_id=pid, nickname=f"p{pid}", **kwargs)  # type: ignore[arg-type]


def _engine_with_catalog(*, coins: int = 500) -> WorldEngine:
    inventory = InventoryService(store=MemoryInventoryStore())
    inventory.bind_catalog(
        {
            1: ItemDefinition(id=1, name="Blue", kind=ItemKind.COLOR, cost=0),
            2: ItemDefinition(id=2, name="Red", kind=ItemKind.COLOR, cost=20),
            413: ItemDefinition(id=413, name="Beta Hat", kind=ItemKind.HEAD, cost=0),
            700: ItemDefinition(id=700, name="Scarf", kind=ItemKind.NECK, cost=100),
            801: ItemDefinition(id=801, name="Photo", kind=ItemKind.PHOTO, cost=50),
        }
    )
    economy = EconomyService(store=MemoryEconomyStore(balances={1: coins, 2: coins}))
    return WorldEngine(
        world_id="1",
        capacity=50,
        inventory=inventory,
        economy=economy,
    )


def test_inventory_and_setting_action_keys_and_bodies() -> None:
    assert xt_action_key(XtCategory.INVENTORY, InventoryAction.GET_INVENTORY) == "i#gi"
    assert xt_action_key(XtCategory.INVENTORY, InventoryAction.ADD_ITEM) == "i#ai"
    assert xt_action_key(XtCategory.SETTING, SettingAction.UPDATE_COLOR) == "s#upc"
    assert xt_action_key(XtCategory.SETTING, SettingAction.UPDATE_HEAD) == "s#uph"
    assert xt_action_key(XtCategory.SETTING, SettingAction.UPDATE_FACE) == "s#upf"
    assert xt_action_key(XtCategory.SETTING, SettingAction.UPDATE_NECK) == "s#upn"
    assert xt_action_key(XtCategory.SETTING, SettingAction.UPDATE_BODY) == "s#upb"
    assert xt_action_key(XtCategory.SETTING, SettingAction.UPDATE_HAND) == "s#upa"
    assert xt_action_key(XtCategory.SETTING, SettingAction.UPDATE_FEET) == "s#upe"
    assert xt_action_key(XtCategory.SETTING, SettingAction.UPDATE_FLAG) == "s#upl"
    assert xt_action_key(XtCategory.SETTING, SettingAction.UPDATE_PHOTO) == "s#upp"

    ai = decode_packet("%xt%i%ai%100%413%")
    body = body_from_packet(AddItemBody, ai)
    assert isinstance(body, AddItemBody)
    assert body.item_id == 413

    upc = decode_packet("%xt%s%upc%100%1%")
    equip = body_from_packet(EquipItemBody, upc)
    assert isinstance(equip, EquipItemBody)
    assert equip.item_id == 1

    unequip = body_from_packet(EquipItemBody, decode_packet("%xt%s%uph%100%0%"))
    assert isinstance(unequip, EquipItemBody)
    assert unequip.item_id == 0


def test_inventory_packets_and_adapters_encode() -> None:
    assert inventory_item_ids([413, 1, 2]) == (1, 2, 413)
    assert parse_item_id(("413",)) == 413
    assert parse_item_id(("0",)) == 0
    assert parse_item_id(()) is None
    assert parse_item_id(("bad",)) is None

    assert GetInventoryPacket(item_ids=(1, 413), room_id=5).encode() == "%xt%gi%5%1%413%"
    assert GetInventoryPacket(item_ids=(), room_id=-1).encode() == "%xt%gi%-1%"
    assert AddItemPacket(item_id=413, coins=400, room_id=1).encode() == "%xt%ai%1%413%400%"
    assert (
        UpdatePlayerClothingPacket(
            action=SettingAction.UPDATE_HEAD,
            penguin_id=7,
            item_id=413,
            room_id=3,
        ).encode()
        == "%xt%uph%3%7%413%"
    )
    assert (
        UpdatePlayerClothingPacket(
            action=SettingAction.UPDATE_HEAD,
            penguin_id=7,
            item_id=0,
            room_id=3,
        ).encode()
        == "%xt%uph%3%7%0%"
    )


def test_routers_mount_on_world_router() -> None:
    router = build_world_router()
    assert inventory_router.prefix is XtCategory.INVENTORY
    assert setting_router.prefix is XtCategory.SETTING
    keys = {key for (_phase, key) in router._handlers}  # noqa: SLF001
    assert "i#gi" in keys
    assert "i#ai" in keys
    assert "s#upc" in keys
    assert "s#upp" in keys


@pytest.mark.asyncio
async def test_get_inventory_and_buy_as2_as3() -> None:
    for capability in (Capability.AS2, Capability.AS3):
        engine = _engine_with_catalog()
        assert engine.inventory is not None
        player = _player(1, capability=capability)
        session = memory_session(f"s-{capability.value}", player)
        await engine.attach_session(session, player)
        session.phase = ConnectionPhase.WORLD
        router = build_world_router()
        deps = HandlerDeps().bind(session, engine)

        ok = await router.dispatch(
            ConnectionPhase.WORLD,
            decode_packet("%xt%i%gi%-1%"),
            deps,
            session=session,
        )
        assert ok
        assert session.outbound[-1] == GetInventoryPacket(item_ids=(), room_id=-1).encode()

        session.outbound.clear()
        ok = await router.dispatch(
            ConnectionPhase.WORLD,
            decode_packet("%xt%i%ai%-1%413%"),
            deps,
            session=session,
        )
        assert ok
        assert (
            session.outbound[-1]
            == AddItemPacket(item_id=413, coins=500, room_id=-1).encode()
        )
        assert 413 in player.inventory

        session.outbound.clear()
        ok = await router.dispatch(
            ConnectionPhase.WORLD,
            decode_packet("%xt%i%gi%-1%"),
            deps,
            session=session,
        )
        assert ok
        assert (
            session.outbound[-1]
            == GetInventoryPacket(item_ids=inventory_item_ids([413]), room_id=-1).encode()
        )

        session.outbound.clear()
        ok = await router.dispatch(
            ConnectionPhase.WORLD,
            decode_packet("%xt%i%ai%-1%413%"),
            deps,
            session=session,
        )
        assert ok
        assert session.outbound[-1] == WireError.ALREADY_OWNED.as_packet().encode()

        session.outbound.clear()
        ok = await router.dispatch(
            ConnectionPhase.WORLD,
            decode_packet("%xt%i%ai%-1%999%"),
            deps,
            session=session,
        )
        assert ok
        assert session.outbound[-1] == WireError.ITEM_NOT_FOUND.as_packet().encode()

        session.outbound.clear()
        engine.economy = EconomyService(store=MemoryEconomyStore(balances={1: 0}))
        ok = await router.dispatch(
            ConnectionPhase.WORLD,
            decode_packet("%xt%i%ai%-1%700%"),
            deps,
            session=session,
        )
        assert ok
        assert session.outbound[-1] == WireError.INSUFFICIENT_FUNDS.as_packet().encode()


@pytest.mark.asyncio
async def test_equip_and_remove_broadcast() -> None:
    engine = _engine_with_catalog()
    assert engine.inventory is not None
    await engine.inventory.buy(1, 1)
    await engine.inventory.buy(1, 413)

    player = _player(1)
    other = _player(2)
    session = memory_session("s1", player)
    session2 = memory_session("s2", other)
    await engine.attach_session(session, player)
    await engine.attach_session(session2, other)
    session.phase = ConnectionPhase.WORLD
    session2.phase = ConnectionPhase.WORLD

    joined = await engine.rooms.join(session, 100)
    assert not isinstance(joined, WireError)
    joined2 = await engine.rooms.join(session2, 100)
    assert not isinstance(joined2, WireError)
    session.outbound.clear()
    session2.outbound.clear()

    router = build_world_router()
    deps = HandlerDeps().bind(session, engine)

    ok = await router.dispatch(
        ConnectionPhase.WORLD,
        decode_packet("%xt%s%uph%-1%413%"),
        deps,
        session=session,
    )
    assert ok
    expected = UpdatePlayerClothingPacket(
        action=SettingAction.UPDATE_HEAD,
        penguin_id=1,
        item_id=413,
        room_id=player.room_id or -1,
    ).encode()
    assert expected in session.outbound
    assert expected in session2.outbound
    assert player.head == 413
    assert ClothingSlot.HEAD.value == "head"

    session.outbound.clear()
    session2.outbound.clear()
    ok = await router.dispatch(
        ConnectionPhase.WORLD,
        decode_packet("%xt%s%uph%-1%0%"),
        deps,
        session=session,
    )
    assert ok
    removed = UpdatePlayerClothingPacket(
        action=SettingAction.UPDATE_HEAD,
        penguin_id=1,
        item_id=0,
        room_id=player.room_id or -1,
    ).encode()
    assert removed in session.outbound
    assert removed in session2.outbound
    assert player.head == 0

    # Invalid equip is a silent no-op (classic client contract).
    session.outbound.clear()
    before = list(session.outbound)
    ok = await router.dispatch(
        ConnectionPhase.WORLD,
        decode_packet("%xt%s%upc%-1%2%"),  # not owned
        deps,
        session=session,
    )
    assert ok
    assert session.outbound == before
