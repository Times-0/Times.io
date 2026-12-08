"""StampService domain: list / earn / recent sync."""

from __future__ import annotations

import pytest

from timesio.domain.stamp import (
    MemoryStampStore,
    StampCatalogEntry,
    StampError,
    StampService,
)


def _service(*stamp_ids: int) -> StampService:
    service = StampService(store=MemoryStampStore())
    service.bind_catalog(
        [
            StampCatalogEntry(id=stamp_id, category_id=1, name=f"s{stamp_id}")
            for stamp_id in stamp_ids
        ]
    )
    return service


@pytest.mark.asyncio
async def test_earn_list_and_duplicate() -> None:
    service = _service(14, 22)

    assert await service.list_stamp_ids(1) == []
    assert await service.has_stamp(1, 14) is False

    earned = await service.earn(1, 14)
    assert earned is not None
    assert earned.stamp_id == 14
    assert earned.is_recent is True
    assert await service.has_stamp(1, 14) is True
    assert await service.list_stamp_ids(1) == [14]

    again = await service.earn(1, 14)
    assert again is None

    await service.earn(1, 22)
    assert await service.list_stamp_ids(1) == [14, 22]


@pytest.mark.asyncio
async def test_unknown_stamp_raises() -> None:
    service = _service(14)
    with pytest.raises(StampError):
        await service.earn(1, 99)


@pytest.mark.asyncio
async def test_consume_recent_clears_flags() -> None:
    service = _service(14, 22, 30)
    await service.earn(1, 22)
    await service.earn(1, 14)
    await service.earn(1, 30)

    recent = await service.consume_recent(1)
    assert recent == [14, 22, 30]
    assert await service.consume_recent(1) == []
    assert await service.list_stamp_ids(1) == [14, 22, 30]
    rows = await service.list_earned(1)
    assert all(not row.is_recent for row in rows)
