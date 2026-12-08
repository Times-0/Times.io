"""Ninja / Sensei entry domain service stubs."""

from __future__ import annotations

import pytest

from timesio.domain.ninja import (
    FIRE_LEVELS,
    NINJA_BELT_LEVELS,
    SNOW_LEVELS,
    WATER_LEVELS,
    MemoryNinjaStore,
    NinjaCard,
    NinjaProgressState,
    NinjaService,
    cards_payload,
)


@pytest.mark.asyncio
async def test_default_progress_and_cards_empty() -> None:
    service = NinjaService(store=MemoryNinjaStore())
    state = await service.get_progress(7)
    assert state == NinjaProgressState(penguin_id=7)
    assert await service.list_cards(7) == []
    assert cards_payload([]) == ""


@pytest.mark.asyncio
async def test_save_progress_and_card_bag() -> None:
    service = NinjaService(store=MemoryNinjaStore())
    saved = await service.save_progress(
        NinjaProgressState(
            penguin_id=3,
            rank=4,
            progress=55,
            fire_rank=2,
            fire_progress=40,
            water_rank=1,
            water_progress=10,
            snow_rank=3,
            snow_progress=7,
        )
    )
    assert saved.rank == 4
    loaded = await service.get_progress(3)
    assert loaded.fire_rank == 2
    assert loaded.snow_progress == 7

    await service.set_card(3, 15, 2)
    await service.set_card(3, 23, 1)
    cards = await service.list_cards(3)
    assert cards == [NinjaCard(15, 2), NinjaCard(23, 1)]
    assert cards_payload(cards) == "15,2|23,1"

    await service.set_card(3, 15, 0)
    assert await service.list_cards(3) == [NinjaCard(23, 1)]


def test_percent_helpers_clamp_and_cap() -> None:
    service = NinjaService()
    mid = NinjaProgressState(penguin_id=1, rank=2, progress=150, fire_progress=-5)
    assert service.belt_percent(mid) == 100
    assert service.fire_percent(mid) == 0

    belt_cap = NinjaProgressState(penguin_id=1, rank=NINJA_BELT_LEVELS - 1, progress=99)
    assert service.belt_percent(belt_cap) == 0
    fire_cap = NinjaProgressState(penguin_id=1, fire_rank=FIRE_LEVELS - 1, fire_progress=50)
    assert service.fire_percent(fire_cap) == 0
    water_cap = NinjaProgressState(
        penguin_id=1,
        water_rank=WATER_LEVELS - 1,
        water_progress=50,
    )
    assert service.water_percent(water_cap) == 0
    assert SNOW_LEVELS == 24
