"""Toy bag / redemption inventory domain service."""

from __future__ import annotations

import pytest

from timesio.domain.toy import MemoryToyStore, ToyError, ToyService
from timesio.errors import WireError


@pytest.mark.asyncio
async def test_bag_add_list_owns_and_duplicate() -> None:
    service = ToyService(store=MemoryToyStore())
    assert await service.list_bag(1) == []
    assert await service.add_to_bag(1, 15007) is True
    assert await service.add_to_bag(1, 15007) is False
    assert await service.add_to_bag(1, 14608) is True
    assert await service.list_bag(1) == [14608, 15007]
    assert await service.owns(1, 15007) is True
    assert await service.owns(1, 99) is False


@pytest.mark.asyncio
async def test_open_requires_bag_or_clothing() -> None:
    service = ToyService(store=MemoryToyStore())
    await service.add_to_bag(1, 15007)

    assert await service.open_toy(1, 15007) == 15007
    assert await service.open_toy(1, 413, clothing_inventory={413}) == 413

    with pytest.raises(ToyError) as missing:
        await service.open_toy(1, 999)
    assert missing.value.wire is WireError.ITEM_NOT_FOUND

    with pytest.raises(ToyError) as invalid:
        await service.open_toy(1, 0)
    assert invalid.value.wire is WireError.ITEM_NOT_FOUND


@pytest.mark.asyncio
async def test_remove_from_bag() -> None:
    service = ToyService(store=MemoryToyStore(bags={1: {7, 8}}))
    assert await service.remove_from_bag(1, 7) is True
    assert await service.remove_from_bag(1, 7) is False
    assert await service.list_bag(1) == [8]
