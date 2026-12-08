"""IgnoreService domain: list / add / remove / is_ignored."""

from __future__ import annotations

import pytest

from timesio.domain.ignore import IgnoreError, IgnoreService, MemoryIgnoreStore


@pytest.mark.asyncio
async def test_add_list_remove_flow() -> None:
    service = IgnoreService(store=MemoryIgnoreStore())
    service.bind_nicknames({2: "bob", 3: "cara"})

    assert await service.list_ignore(1) == []
    assert await service.is_ignored(1, 2) is False

    entry = await service.add(1, 2)
    assert entry is not None
    assert entry.ignored_id == 2
    assert entry.nickname == "bob"
    assert await service.is_ignored(1, 2) is True

    again = await service.add(1, 2)
    assert again is None

    await service.add(1, 3, nickname="cara")
    rows = await service.list_ignore(1)
    assert [row.ignored_id for row in rows] == [2, 3]
    assert rows[0].nickname == "bob"

    assert await service.remove(1, 2) is True
    assert await service.remove(1, 2) is False
    assert await service.is_ignored(1, 2) is False
    assert [row.ignored_id for row in await service.list_ignore(1)] == [3]


@pytest.mark.asyncio
async def test_cannot_ignore_self_or_unknown() -> None:
    service = IgnoreService(store=MemoryIgnoreStore())
    with pytest.raises(IgnoreError):
        await service.add(1, 1)
    with pytest.raises(IgnoreError):
        await service.add(1, 99)
