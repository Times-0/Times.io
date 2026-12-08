"""FurnitureService domain: buy, list, place/move/remove, layout replace."""

from __future__ import annotations

import pytest

from timesio.content.definitions import FurnitureTypeDefinition
from timesio.domain.furniture import (
    FurnitureError,
    FurniturePlacement,
    FurnitureService,
    MemoryFurnitureStore,
)
from timesio.errors import WireError


def _catalog(*ids: int) -> dict[int, FurnitureTypeDefinition]:
    return {
        fid: FurnitureTypeDefinition(
            id=fid,
            name=f"Furni{fid}",
            cost=50,
            max_quantity=5,
        )
        for fid in ids
    }


@pytest.mark.asyncio
async def test_buy_list_and_max_quantity() -> None:
    service = FurnitureService(store=MemoryFurnitureStore())
    service.bind_catalog(_catalog(10, 20))

    bought = await service.buy(1, 10)
    assert bought.owned.quantity == 1
    assert bought.cost == 50
    rows = await service.list_owned(1)
    assert rows == [bought.owned]

    with pytest.raises(FurnitureError) as missing:
        await service.buy(1, 999)
    assert missing.value.wire is WireError.ITEM_NOT_FOUND

    for _ in range(4):
        await service.buy(1, 10)
    with pytest.raises(FurnitureError) as capped:
        await service.buy(1, 10)
    assert capped.value.wire is WireError.MAX_QUANTITY


@pytest.mark.asyncio
async def test_place_move_remove_and_replace_layout() -> None:
    service = FurnitureService(store=MemoryFurnitureStore())
    service.bind_catalog(_catalog(7))
    await service.buy(3, 7)
    await service.buy(3, 7)

    home = await service.place(3, FurniturePlacement(7, x=10, y=20, rotation=1, frame=0))
    assert len(home.placements) == 1
    assert home.placements[0].x == 10

    moved = await service.move(3, 0, x=30, y=40, rotation=2)
    assert moved.placements[0] == FurniturePlacement(7, 30, 40, 2, 0)

    await service.place(3, FurniturePlacement(7, x=1, y=2))
    cleared = await service.remove(3, 0)
    assert len(cleared.placements) == 1
    assert cleared.placements[0].x == 1

    replaced = await service.replace_layout(
        3,
        [
            FurniturePlacement(7, 5, 6, 0, 1),
            FurniturePlacement(7, 7, 8, 1, 0),
        ],
    )
    assert len(replaced.placements) == 2

    with pytest.raises(FurnitureError):
        await service.replace_layout(
            3,
            [
                FurniturePlacement(7, 0, 0),
                FurniturePlacement(7, 1, 1),
                FurniturePlacement(7, 2, 2),
            ],
        )

    empty = await service.replace_layout(3, [])
    assert empty.placements == ()
