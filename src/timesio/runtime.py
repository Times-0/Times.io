"""Python 3.14 runtime helpers (structured concurrency utilities)."""

from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable, Sequence


async def gather_labeled[T](
    jobs: Sequence[tuple[str, Callable[[], Awaitable[T]]]],
) -> dict[str, T]:
    """Run named coroutines under a TaskGroup and return results by label.

    Uses ``asyncio.TaskGroup`` (structured concurrency; preferred on 3.14).
    """
    results: dict[str, T] = {}

    async with asyncio.TaskGroup() as tg:

        async def _run(label: str, factory: Callable[[], Awaitable[T]]) -> None:
            results[label] = await factory()

        for label, factory in jobs:
            tg.create_task(_run(label, factory), name=f"timesio:{label}")

    return results
