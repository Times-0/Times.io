"""IglooInventoryService: floors / igloo types / locations ownership + buy."""

from __future__ import annotations

import pytest

from timesio.content.definitions import (
    FloorDefinition,
    IglooTypeDefinition,
    LocationDefinition,
)
from timesio.domain.igloo_inventory import (
    IglooInventoryError,
    IglooInventoryService,
    MemoryIglooInventoryStore,
)
from timesio.errors import WireError


def _service() -> IglooInventoryService:
    service = IglooInventoryService(store=MemoryIglooInventoryStore())
    service.bind_floors(
        [
            FloorDefinition(id=0, name="Default", cost=0),
            FloorDefinition(id=3, name="Tile", cost=50),
        ]
    )
    service.bind_igloo_types(
        [
            IglooTypeDefinition(id=1, name="Basic", cost=0),
            IglooTypeDefinition(id=5, name="Deluxe", cost=100),
        ]
    )
    service.bind_locations(
        [
            LocationDefinition(id=1, name="Default Loc", cost=0),
            LocationDefinition(id=7, name="Beach", cost=75),
        ]
    )
    return service


@pytest.mark.asyncio
async def test_buy_list_and_already_owned() -> None:
    service = _service()

    floor = await service.buy_floor(1, 3)
    assert floor.asset_id == 3
    assert floor.cost == 50
    assert await service.list_floors(1) == [3]

    igloo = await service.buy_igloo_type(1, 5)
    assert igloo.cost == 100
    assert await service.list_igloo_types(1) == [5]

    location = await service.buy_location(1, 7)
    assert location.cost == 75
    assert await service.list_locations(1) == [7]

    with pytest.raises(IglooInventoryError) as dup:
        await service.buy_floor(1, 3)
    assert dup.value.wire is WireError.ALREADY_OWNED

    with pytest.raises(IglooInventoryError) as missing:
        await service.buy_location(1, 999)
    assert missing.value.wire is WireError.ITEM_NOT_FOUND
