"""Puffle domain scaffold tests: ownership, walking state, player hydration."""

from __future__ import annotations

from datetime import UTC, datetime

import pytest

from timesio.domain.player import PlayerRuntime
from timesio.domain.puffle import (
    CARE_ITEM_MAX_QUANTITY,
    GOLD_OBERRY_ITEM_ID,
    GOLD_PUFFLE_NUGGET_THRESHOLD,
    IGLOO_PUFFLE_CAP,
    MemoryCareItemStore,
    MemoryPuffleStore,
    OwnedPuffle,
    PuffleCareError,
    PuffleCareMeters,
    PuffleService,
    check_puffle_name,
)
from timesio.domain.room import RoomService
from timesio.enums import DigTreasureKind, PuffleCareKind
from timesio.errors import WireError


def _owned(
    *,
    puffle_id: int,
    penguin_id: int,
    puffle_type_id: int,
    walked: bool = False,
) -> OwnedPuffle:
    return OwnedPuffle(
        puffle_id=puffle_id,
        penguin_id=penguin_id,
        puffle_type_id=puffle_type_id,
        name=f"p{puffle_id}",
        care=PuffleCareMeters(health=100, hunger=100, rest=100),
        walked=walked,
        adopted_at=datetime(2026, 1, 1, tzinfo=UTC),
    )


@pytest.mark.asyncio
async def test_memory_store_set_walking_clears_previous() -> None:
    store = MemoryPuffleStore(
        puffles_by_penguin={
            7: [
                _owned(puffle_id=1, penguin_id=7, puffle_type_id=10, walked=True),
                _owned(puffle_id=2, penguin_id=7, puffle_type_id=11, walked=False),
            ]
        }
    )

    selected = await store.set_walking(7, 2)
    assert selected is not None
    assert selected.puffle_id == 2
    rows = await store.list_owned(7)
    assert [row.walked for row in rows] == [False, True]
    walking = await store.get_walking(7)
    assert walking is not None
    assert walking.puffle_id == 2


@pytest.mark.asyncio
async def test_memory_store_set_walking_unknown_puffle_no_mutation() -> None:
    store = MemoryPuffleStore(
        puffles_by_penguin={7: [_owned(puffle_id=1, penguin_id=7, puffle_type_id=10, walked=True)]}
    )

    selected = await store.set_walking(7, 99)
    assert selected is None
    walking = await store.get_walking(7)
    assert walking is not None
    assert walking.puffle_id == 1


@pytest.mark.asyncio
async def test_memory_store_clear_walking_when_none_returns_false() -> None:
    store = MemoryPuffleStore(
        puffles_by_penguin={7: [_owned(puffle_id=1, penguin_id=7, puffle_type_id=10, walked=False)]}
    )
    assert await store.clear_walking(7) is False


@pytest.mark.asyncio
async def test_service_hydrate_player_sets_walking_fields() -> None:
    store = MemoryPuffleStore(
        puffles_by_penguin={9: [_owned(puffle_id=5, penguin_id=9, puffle_type_id=17, walked=True)]}
    )
    service = PuffleService(rooms=RoomService(), store=store)
    player = PlayerRuntime(
        penguin_id=9,
        nickname="n",
        walking_puffle_id=0,
        walking_puffle_type=0,
    )

    walking = await service.hydrate_player(player)
    assert walking is not None
    assert player.walking_puffle_id == 5
    assert player.walking_puffle_type == 17


@pytest.mark.asyncio
async def test_service_set_and_clear_walking_updates_runtime() -> None:
    store = MemoryPuffleStore(
        puffles_by_penguin={3: [_owned(puffle_id=1, penguin_id=3, puffle_type_id=14, walked=False)]}
    )
    service = PuffleService(rooms=RoomService(), store=store)
    player = PlayerRuntime(penguin_id=3, nickname="three")

    selected = await service.set_walking(player, 1)
    assert selected is not None
    assert player.walking_puffle_id == 1
    assert player.walking_puffle_type == 14

    changed = await service.clear_walking(player)
    assert changed is True
    assert player.walking_puffle_id == 0
    assert player.walking_puffle_type == 0


@pytest.mark.asyncio
async def test_service_hydrate_without_walk_preserves_existing_runtime_fields() -> None:
    store = MemoryPuffleStore(
        puffles_by_penguin={3: [_owned(puffle_id=1, penguin_id=3, puffle_type_id=14, walked=False)]}
    )
    service = PuffleService(rooms=RoomService(), store=store)
    player = PlayerRuntime(
        penguin_id=3,
        nickname="three",
        walking_puffle_id=99,
        walking_puffle_type=77,
    )

    selected = await service.hydrate_player(player)
    assert selected is None
    assert player.walking_puffle_id == 99
    assert player.walking_puffle_type == 77


@pytest.mark.asyncio
async def test_service_apply_care_and_adopt() -> None:
    store = MemoryPuffleStore(
        puffles_by_penguin={3: [_owned(puffle_id=1, penguin_id=3, puffle_type_id=14)]}
    )
    service = PuffleService(rooms=RoomService(), store=store)

    outcome = await service.apply_care(3, 1, PuffleCareKind.FEED)
    assert outcome is not None
    assert outcome.cost == 10
    assert outcome.puffle.care.hunger == 100

    adopted = await service.adopt(3, puffle_type_id=2, name="  Snow  ")
    assert adopted.name == "Snow"
    assert adopted.puffle_type_id == 2
    assert len(await store.list_owned(3)) == 2


def test_check_puffle_name_rules() -> None:
    assert check_puffle_name("Fluffy") is True
    assert check_puffle_name("x") is True
    assert check_puffle_name("") is False
    assert check_puffle_name("bad name") is False
    assert check_puffle_name("Toolongnamehere") is False


@pytest.mark.asyncio
async def test_care_item_buy_deliver_and_handler_flag() -> None:
    store = MemoryPuffleStore(
        puffles_by_penguin={
            4: [
                OwnedPuffle(
                    puffle_id=1,
                    penguin_id=4,
                    puffle_type_id=1,
                    name="a",
                    care=PuffleCareMeters(health=40, hunger=40, rest=40),
                    walked=False,
                    adopted_at=datetime(2026, 1, 1, tzinfo=UTC),
                )
            ]
        }
    )
    care = MemoryCareItemStore()
    service = PuffleService(rooms=RoomService(), store=store, care_items=care)

    bought = await service.buy_care_item(4, 1)
    assert bought.quantity == 1
    outcome = await service.deliver_care_item(4, 1, 1)
    assert outcome is not None
    assert outcome.puffle.care.hunger == 55
    assert outcome.celebration is False
    assert await care.quantity(4, 1) == 0

    # Free sleep item does not require inventory ownership.
    sleep = await service.deliver_care_item(4, 1, 37)
    assert sleep is not None
    assert sleep.puffle.care.rest == 60

    with pytest.raises(PuffleCareError) as exc:
        await service.buy_care_item(4, 999)
    assert exc.value.wire is WireError.ITEM_NOT_FOUND

    care.items[4] = {2: CARE_ITEM_MAX_QUANTITY}
    with pytest.raises(PuffleCareError) as exc2:
        await service.buy_care_item(4, 2)
    assert exc2.value.wire is WireError.MAX_QUANTITY

    assert service.is_puffle_handler(4) is False
    service.set_puffle_handler(4, enabled=True)
    assert service.is_puffle_handler(4) is True


@pytest.mark.asyncio
async def test_dig_gold_backyard_and_hat() -> None:
    store = MemoryPuffleStore(
        puffles_by_penguin={
            8: [
                _owned(puffle_id=1, penguin_id=8, puffle_type_id=1, walked=True),
                _owned(puffle_id=2, penguin_id=8, puffle_type_id=2, walked=False),
            ]
        }
    )
    care = MemoryCareItemStore()
    service = PuffleService(rooms=RoomService(), store=store, care_items=care)
    player = PlayerRuntime(penguin_id=8, nickname="eight")
    await service.hydrate_player(player)

    # Passive dig fails when meters are too low; on-command always yields coins.
    low = await service.store.update_care(
        8, 1, PuffleCareMeters(health=10, hunger=10, rest=10)
    )
    assert low is not None
    miss = await service.dig(8, on_command=False)
    assert miss is not None and miss.nodig is True

    await service.store.update_care(8, 1, PuffleCareMeters(100, 100, 100))
    hit = await service.dig(8, on_command=True)
    assert hit is not None
    assert hit.nodig is False
    assert hit.treasure is DigTreasureKind.COINS
    assert hit.quantity >= 10
    assert service.dig_cooldown_remaining(8, now=service.dig_last_at[8]) == 120

    # Gold O'Berry enables nugget digs; reveal needs threshold.
    berry = await service.deliver_care_item(8, 1, GOLD_OBERRY_ITEM_ID)
    assert berry is not None and berry.gold_oberry is True
    assert service.can_dig_gold[8] is True
    gold = await service.dig(8, on_command=True)
    assert gold is not None
    assert gold.treasure is DigTreasureKind.GOLDEN
    assert gold.nuggets == 1
    assert service.can_reveal_gold_puffle(8) is False
    service.nuggets[8] = GOLD_PUFFLE_NUGGET_THRESHOLD
    assert service.can_reveal_gold_puffle(8) is True

    parked = await service.swap_place(8, 2, backyard=True)
    assert parked is not None and parked.backyard is True
    swapped = await service.walk_swap(player, 2, park_previous_in_backyard=True)
    assert swapped is not None and swapped.puffle_id == 2
    assert player.walking_puffle_id == 2
    prev = await store.get_owned(8, 1)
    assert prev is not None and prev.backyard is True

    await care.add(8, 37, 1)
    hatted = await service.set_hat(8, 2, 37)
    assert hatted is not None and hatted.hat == 37
    cleared = await service.set_hat(8, 2, 0)
    assert cleared is not None and cleared.hat == 0

    # Cap: filling igloo blocks move from backyard.
    for idx in range(3, 3 + IGLOO_PUFFLE_CAP):
        await store.adopt(8, puffle_type_id=1, name=f"n{idx}")
    with pytest.raises(PuffleCareError) as exc:
        await service.swap_place(8, 1, backyard=False)
    assert exc.value.wire is WireError.MAX_IGLOO_PUFFLES

    assert await service.return_puffle(player, 2) is True
    assert await store.get_owned(8, 2) is None
    assert player.walking_puffle_id == 0
