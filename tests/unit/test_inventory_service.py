"""InventoryService domain: list / buy / equip / unequip against catalog + profile."""

from __future__ import annotations

import pytest

from timesio.content.definitions import ItemDefinition
from timesio.domain.inventory import (
    InventoryError,
    InventoryService,
    MemoryInventoryStore,
)
from timesio.enums import ClothingSlot, ItemKind, SettingAction
from timesio.errors import WireError


def _catalog() -> dict[int, ItemDefinition]:
    return {
        1: ItemDefinition(id=1, name="Blue", kind=ItemKind.COLOR, cost=0),
        2: ItemDefinition(id=2, name="Red", kind=ItemKind.COLOR, cost=20),
        413: ItemDefinition(id=413, name="Beta Hat", kind=ItemKind.HEAD, cost=0),
        500: ItemDefinition(
            id=500,
            name="Member Scarf",
            kind=ItemKind.NECK,
            cost=50,
            member_only=True,
        ),
        801: ItemDefinition(id=801, name="Background", kind=ItemKind.PHOTO, cost=100),
    }


@pytest.mark.asyncio
async def test_buy_list_duplicate_and_member_gate() -> None:
    service = InventoryService(store=MemoryInventoryStore())
    service.bind_catalog(_catalog())

    bought = await service.buy(1, 413)
    assert bought.item_id == 413
    assert bought.cost == 0
    assert await service.list_owned(1) == [413]

    with pytest.raises(InventoryError) as duplicate:
        await service.buy(1, 413)
    assert duplicate.value.wire is WireError.ALREADY_OWNED

    with pytest.raises(InventoryError) as missing:
        await service.buy(1, 999)
    assert missing.value.wire is WireError.ITEM_NOT_FOUND

    with pytest.raises(InventoryError) as member:
        await service.buy(1, 500, is_member=False)
    assert member.value.wire is WireError.MEMBER_ONLY

    await service.buy(1, 500, is_member=True)
    assert 500 in await service.list_owned(1)


@pytest.mark.asyncio
async def test_equip_and_unequip_slots() -> None:
    store = MemoryInventoryStore()
    service = InventoryService(store=store)
    service.bind_catalog(_catalog())
    await service.buy(7, 1)
    await service.buy(7, 413)
    await service.buy(7, 801)

    color = await service.equip(7, SettingAction.UPDATE_COLOR, 1)
    assert color.slot is ClothingSlot.COLOR
    assert color.item_id == 1
    assert color.action is SettingAction.UPDATE_COLOR

    head = await service.equip(7, SettingAction.UPDATE_HEAD, 413)
    assert head.item_id == 413
    assert (await service.get_outfit(7)).head == 413

    removed = await service.unequip(7, SettingAction.UPDATE_HEAD)
    assert removed.item_id == 0
    assert (await service.get_outfit(7)).head == 0

    with pytest.raises(InventoryError) as color_off:
        await service.unequip(7, SettingAction.UPDATE_COLOR)
    assert color_off.value.wire is WireError.ITEM_NOT_FOUND

    with pytest.raises(InventoryError) as wrong_kind:
        await service.equip(7, SettingAction.UPDATE_HEAD, 801)
    assert wrong_kind.value.wire is WireError.ITEM_NOT_FOUND

    with pytest.raises(InventoryError) as not_owned:
        await service.equip(7, SettingAction.UPDATE_COLOR, 2)
    assert not_owned.value.wire is WireError.ITEM_NOT_FOUND


@pytest.mark.asyncio
async def test_remove_owned_helper() -> None:
    store = MemoryInventoryStore()
    service = InventoryService(store=store)
    service.bind_catalog(_catalog())
    await service.buy(3, 413)
    assert await store.remove_owned(3, 413) is True
    assert await store.remove_owned(3, 413) is False
    assert await service.list_owned(3) == []
