"""EPF mission entry stubs — System Defender + Spy Drills domain."""

from __future__ import annotations

import random

import pytest

from timesio.content.definitions import ItemDefinition
from timesio.domain.epf import EpfError, EpfService, MemoryEpfStore
from timesio.domain.epf_missions import (
    SPY_DRILL_OFFER_COUNT,
    SPY_DRILL_POOL_SIZE,
    SPY_DRILL_REWARD_CAP,
    SPY_DRILLS,
    SYSTEM_DEFENDER,
    SYSTEM_DEFENDER_REWARD_CAP,
    clamp_reward_medals,
    offer_spy_drills,
)
from timesio.domain.inventory import InventoryService, MemoryInventoryStore
from timesio.domain.stamp import StampCatalogEntry, StampService
from timesio.enums import EpfMedalCheckCode, ItemKind, SystemDefenderLevel
from timesio.errors import WireError


def _service() -> EpfService:
    inventory = InventoryService(store=MemoryInventoryStore())
    inventory.bind_catalog(
        [
            ItemDefinition(
                id=430,
                name="EPF Suit",
                kind=ItemKind.BODY,
                cost=2,
                is_epf=True,
            ),
        ]
    )
    return EpfService(store=MemoryEpfStore(), inventory=inventory)


def test_system_defender_and_spy_drills_definitions() -> None:
    assert SYSTEM_DEFENDER.key == "system_defender"
    assert SystemDefenderLevel.TUTORIAL in SYSTEM_DEFENDER.levels
    assert SystemDefenderLevel.TRACK_HERBERT in SYSTEM_DEFENDER.levels
    assert SPY_DRILLS.pool_size == SPY_DRILL_POOL_SIZE
    assert SPY_DRILLS.offer_count == SPY_DRILL_OFFER_COUNT
    assert clamp_reward_medals(99, cap=45) == 45
    assert clamp_reward_medals(-3, cap=6) == 0


def test_offer_spy_drills_deterministic() -> None:
    offer = offer_spy_drills(rng=random.Random(7))
    assert len(offer.drill_ids) == 3
    assert len(set(offer.drill_ids)) == 3
    assert all(1 <= drill_id <= SPY_DRILL_POOL_SIZE for drill_id in offer.drill_ids)
    assert 1 <= offer.difficulty <= 6
    assert offer.drills_token() == ",".join(str(i) for i in offer.drill_ids)


@pytest.mark.asyncio
async def test_grant_system_defender_reward_caps_and_requires_agent() -> None:
    epf = _service()
    with pytest.raises(EpfError) as not_agent:
        await epf.grant_system_defender_reward(1, 10)
    assert not_agent.value.wire is WireError.MISSING_ITEM

    await epf.activate_agent(1)
    state = await epf.grant_system_defender_reward(1, 100)
    assert state.career_medals == SYSTEM_DEFENDER_REWARD_CAP
    assert state.agent_medals == SYSTEM_DEFENDER_REWARD_CAP

    again = await epf.grant_system_defender_reward(1, 5)
    assert again.career_medals == SYSTEM_DEFENDER_REWARD_CAP + 5
    assert again.agent_medals == SYSTEM_DEFENDER_REWARD_CAP + 5


@pytest.mark.asyncio
async def test_complete_spy_drill_caps_medals() -> None:
    epf = _service()
    await epf.activate_agent(2)
    state = await epf.complete_spy_drill(2, 99)
    assert state.career_medals == SPY_DRILL_REWARD_CAP
    assert state.agent_medals == SPY_DRILL_REWARD_CAP


@pytest.mark.asyncio
async def test_check_medal_stamp_codes() -> None:
    epf = _service()
    assert (
        await epf.check_medal_stamp(3, 100, has_stamp=False)
        is EpfMedalCheckCode.NOT_AN_AGENT
    )
    await epf.activate_agent(3)
    assert (
        await epf.check_medal_stamp(3, 100, has_stamp=False)
        is EpfMedalCheckCode.NO_EARNED_MEDAL
    )
    assert (
        await epf.check_medal_stamp(3, 100, has_stamp=True)
        is EpfMedalCheckCode.ALREADY_HAS_MEDAL
    )

    stamps = StampService()
    stamps.bind_catalog(
        [
            StampCatalogEntry(id=100, category_id=1, name="Bug Overload"),
        ]
    )
    await stamps.earn(3, 100)
    assert await stamps.has_stamp(3, 100)
