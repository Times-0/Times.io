"""Player avatar TransformService (cooldown + persist)."""

from __future__ import annotations

import pytest

from timesio.domain.player import PlayerRuntime
from timesio.domain.transform import (
    TRANSFORM_COOLDOWN_SECONDS,
    MemoryTransformStore,
    TransformError,
    TransformResult,
    TransformService,
)
from timesio.errors import WireError


def _player(pid: int = 1, *, avatar: int = 0) -> PlayerRuntime:
    return PlayerRuntime(penguin_id=pid, nickname=f"p{pid}", avatar=avatar)


@pytest.mark.asyncio
async def test_set_transform_updates_runtime_and_store() -> None:
    store = MemoryTransformStore()
    service = TransformService(store=store, cooldown_seconds=0.0)
    player = _player()

    result = await service.set_transform(player, 15)
    assert isinstance(result, TransformResult)
    assert result.avatar_id == 15
    assert player.avatar == 15
    assert await store.get_avatar(1) == 15

    cleared = await service.set_transform(player, 0)
    assert isinstance(cleared, TransformResult)
    assert player.avatar == 0
    assert await store.get_avatar(1) == 0


@pytest.mark.asyncio
async def test_set_transform_cooldown_busy() -> None:
    service = TransformService(
        store=MemoryTransformStore(),
        cooldown_seconds=TRANSFORM_COOLDOWN_SECONDS,
    )
    player = _player()
    first = await service.set_transform(player, 12)
    assert isinstance(first, TransformResult)

    second = await service.set_transform(player, 13)
    assert isinstance(second, TransformError)
    assert second.wire is WireError.BUSY
    assert player.avatar == 12


@pytest.mark.asyncio
async def test_set_transform_rejects_negative() -> None:
    service = TransformService(store=MemoryTransformStore(), cooldown_seconds=0.0)
    player = _player()
    result = await service.set_transform(player, -1)
    assert isinstance(result, TransformError)
    assert result.wire is WireError.ITEM_NOT_FOUND
    assert player.avatar == 0


@pytest.mark.asyncio
async def test_set_transform_persist_false_skips_store() -> None:
    store = MemoryTransformStore(avatars={1: 3})
    service = TransformService(store=store, cooldown_seconds=0.0)
    player = _player(avatar=3)
    result = await service.set_transform(player, 99, persist=False)
    assert isinstance(result, TransformResult)
    assert player.avatar == 99
    assert await store.get_avatar(1) == 3
