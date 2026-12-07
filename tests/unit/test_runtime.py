"""Python 3.14 runtime helpers."""

from __future__ import annotations

import pytest

from timesio.runtime import gather_labeled


@pytest.mark.asyncio
async def test_gather_labeled_taskgroup() -> None:
    async def one() -> int:
        return 1

    async def two() -> int:
        return 2

    out = await gather_labeled([("a", one), ("b", two)])
    assert out == {"a": 1, "b": 2}
