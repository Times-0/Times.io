"""Party cookie / quest domain service."""

from __future__ import annotations

import pytest

from timesio.domain.economy import EconomyService, MemoryEconomyStore
from timesio.domain.party import (
    COMMUNICATOR_MSG_LEN,
    MSG_VIEWED_LEN,
    QUEST_COIN_CAP,
    QUEST_TASK_LEN,
    MemoryPartyStore,
    PartyCookie,
    PartyError,
    PartyService,
    RedisPartyStore,
)
from timesio.domain.player import PlayerRuntime
from timesio.domain.session import memory_session
from timesio.enums import Capability, CoinLedgerReason
from timesio.infra.redis import FakeRedis
from timesio.protocol.packets import PartyCookiePacket, PartyQuestUpdatePacket


def _player(pid: int = 1) -> PlayerRuntime:
    return PlayerRuntime(
        penguin_id=pid,
        nickname=f"p{pid}",
        capability=Capability.AS3,
    )


@pytest.mark.asyncio
async def test_default_cookie_round_trip_and_bits() -> None:
    store = MemoryPartyStore()
    economy = EconomyService(store=MemoryEconomyStore())
    service = PartyService(store=store, economy=economy)
    session = memory_session("s1", _player(7))
    session.player.room_id = 2  # type: ignore[union-attr]

    result = await service.get_cookie(session)
    assert result.cookie == PartyCookie.default()
    assert PartyCookiePacket(
        cookie_json=result.cookie.wire_json(),
        room_id=2,
    ).encode() in session.outbound
    assert len(result.cookie.msg_viewed) == MSG_VIEWED_LEN
    assert len(result.cookie.communicator_msg) == COMMUNICATOR_MSG_LEN
    assert len(result.cookie.quest_task_status) == QUEST_TASK_LEN

    session.outbound.clear()
    updated = await service.mark_message_viewed(session, 3)
    assert updated.msg_viewed[3] == 1
    again = await service.mark_message_viewed(session, 3)
    assert again.msg_viewed[3] == 1

    await service.mark_communicator_message_viewed(session, 1)
    await service.complete_quest_task(session, 9)
    cookie = await store.get(7)
    assert cookie is not None
    assert cookie.communicator_msg[1] == 1
    assert cookie.quest_task_status[9] == 1


@pytest.mark.asyncio
async def test_quest_update_caps_credits_and_cooldown() -> None:
    economy_store = MemoryEconomyStore()
    economy = EconomyService(store=economy_store)
    service = PartyService(
        store=MemoryPartyStore(),
        economy=economy,
        quest_cooldown_seconds=60.0,
    )
    session = memory_session("s1", _player(3))
    session.player.room_id = -1  # type: ignore[union-attr]

    result = await service.quest_update(session, coins=50)
    assert not isinstance(result, PartyError)
    assert result.credited == QUEST_COIN_CAP
    assert result.coins == QUEST_COIN_CAP
    assert economy_store.ledger[-1].reason is CoinLedgerReason.PARTY_QUEST
    assert PartyQuestUpdatePacket(coins=QUEST_COIN_CAP).encode() in session.outbound

    session.outbound.clear()
    cooled = await service.quest_update(session, coins=1)
    assert isinstance(cooled, PartyError)
    assert cooled.wire is not None


@pytest.mark.asyncio
async def test_redis_party_store_persists_cookie() -> None:
    redis = FakeRedis()
    store = RedisPartyStore(redis=redis)
    cookie = PartyCookie.default().model_copy(
        update={"msg_viewed": (1,) + (0,) * (MSG_VIEWED_LEN - 1)}
    )
    await store.put(42, cookie)
    loaded = await store.get(42)
    assert loaded == cookie
    assert await store.get(99) is None
