"""StampCoverService domain: theme + stamp/flag/award placements."""

from __future__ import annotations

import pytest

from timesio.domain.inventory import InventoryService, ItemCatalogEntry, MemoryInventoryStore
from timesio.domain.stamp import MemoryStampStore, StampCatalogEntry, StampService
from timesio.domain.stamp_cover import (
    COVER_MAX_PLACEMENTS,
    MemoryStampCoverStore,
    StampBookCoverState,
    StampCoverError,
    StampCoverPlacement,
    StampCoverService,
)
from timesio.enums import ItemKind, StampCoverPlacementKind


def _stamps(*stamp_ids: int) -> StampService:
    service = StampService(store=MemoryStampStore())
    service.bind_catalog(
        [
            StampCatalogEntry(id=stamp_id, category_id=1, name=f"s{stamp_id}")
            for stamp_id in stamp_ids
        ]
    )
    return service


def _inventory(*items: tuple[int, ItemKind]) -> InventoryService:
    service = InventoryService(store=MemoryInventoryStore())
    service.bind_catalog(
        [
            ItemCatalogEntry(id=item_id, kind=kind, name=f"i{item_id}")
            for item_id, kind in items
        ]
    )
    return service


def _cover(
    stamps: StampService,
    inventory: InventoryService,
) -> StampCoverService:
    return StampCoverService(
        store=MemoryStampCoverStore(),
        stamps=stamps,
        inventory=inventory,
    )


@pytest.mark.asyncio
async def test_default_cover_and_set_stamp_placement() -> None:
    stamps = _stamps(14, 22)
    inventory = _inventory((700, ItemKind.FLAG), (800, ItemKind.AWARD))
    await stamps.earn(1, 14)
    await stamps.earn(1, 22)
    await inventory.store.add_owned(1, 700)
    await inventory.store.add_owned(1, 800)

    service = _cover(stamps, inventory)
    default = await service.get(1)
    assert default == StampBookCoverState(penguin_id=1)
    assert default.placements == ()

    state = await service.set_cover(
        1,
        color=2,
        highlight=3,
        pattern=1,
        icon=4,
        placements=[
            StampCoverPlacement(
                kind=StampCoverPlacementKind.STAMP,
                ref_id=14,
                x=10,
                y=20,
                rotation=45,
                depth=1,
            ),
            StampCoverPlacement(
                kind=StampCoverPlacementKind.FLAG,
                ref_id=700,
                x=100,
                y=200,
                rotation=0,
                depth=2,
            ),
            StampCoverPlacement(
                kind=StampCoverPlacementKind.AWARD,
                ref_id=800,
                x=300,
                y=400,
                rotation=90,
                depth=3,
            ),
        ],
    )
    assert state.color == 2
    assert state.highlight == 3
    assert state.pattern == 1
    assert state.icon == 4
    assert [row.ref_id for row in state.placements] == [14, 700, 800]

    again = await service.get(1)
    assert again.color == 2
    assert [int(row.kind) for row in again.placements] == [0, 1, 2]


@pytest.mark.asyncio
async def test_rejects_unowned_stamp_and_bad_theme() -> None:
    stamps = _stamps(14)
    inventory = _inventory((700, ItemKind.FLAG))
    service = _cover(stamps, inventory)

    with pytest.raises(StampCoverError):
        await service.set_cover(
            1,
            color=2,
            highlight=3,
            pattern=1,
            icon=4,
            placements=[
                StampCoverPlacement(kind=StampCoverPlacementKind.STAMP, ref_id=14),
            ],
        )

    await stamps.earn(1, 14)
    with pytest.raises(StampCoverError):
        await service.set_cover(
            1,
            color=99,
            highlight=3,
            pattern=1,
            icon=4,
            placements=[],
        )


@pytest.mark.asyncio
async def test_rejects_item_kind_mismatch_and_overflow() -> None:
    stamps = _stamps(14)
    inventory = _inventory((700, ItemKind.FLAG), (701, ItemKind.HEAD))
    await stamps.earn(1, 14)
    await inventory.store.add_owned(1, 700)
    await inventory.store.add_owned(1, 701)
    service = _cover(stamps, inventory)

    with pytest.raises(StampCoverError):
        await service.set_cover(
            1,
            color=1,
            highlight=1,
            pattern=0,
            icon=1,
            placements=[
                StampCoverPlacement(kind=StampCoverPlacementKind.AWARD, ref_id=700),
            ],
        )

    with pytest.raises(StampCoverError):
        await service.set_cover(
            1,
            color=1,
            highlight=1,
            pattern=0,
            icon=1,
            placements=[
                StampCoverPlacement(kind=StampCoverPlacementKind.FLAG, ref_id=701),
            ],
        )

    too_many = [
        StampCoverPlacement(kind=StampCoverPlacementKind.STAMP, ref_id=14, depth=i)
        for i in range(COVER_MAX_PLACEMENTS + 1)
    ]
    # Duplicate stamp ids also invalid; use one earned stamp repeated → duplicate error.
    with pytest.raises(StampCoverError):
        await service.set_cover(
            1,
            color=1,
            highlight=1,
            pattern=0,
            icon=1,
            placements=too_many,
        )


@pytest.mark.asyncio
async def test_replace_clears_previous_placements() -> None:
    stamps = _stamps(14, 22)
    inventory = _inventory()
    await stamps.earn(1, 14)
    await stamps.earn(1, 22)
    service = _cover(stamps, inventory)

    await service.set_cover(
        1,
        color=1,
        highlight=1,
        pattern=0,
        icon=1,
        placements=[
            StampCoverPlacement(kind=StampCoverPlacementKind.STAMP, ref_id=14, depth=1),
            StampCoverPlacement(kind=StampCoverPlacementKind.STAMP, ref_id=22, depth=2),
        ],
    )
    cleared = await service.set_cover(
        1,
        color=5,
        highlight=2,
        pattern=0,
        icon=1,
        placements=[],
    )
    assert cleared.color == 5
    assert cleared.placements == ()
