"""Typed ``party#`` cookie / quest handlers — AS2 + AS3."""

from __future__ import annotations

import pytest

from timesio.domain.economy import EconomyService, MemoryEconomyStore
from timesio.domain.party import QUEST_COIN_CAP, PartyCookie
from timesio.domain.player import PlayerRuntime
from timesio.domain.session import memory_session
from timesio.domain.world import WorldEngine
from timesio.enums import (
    Capability,
    ConnectionPhase,
    PartyAction,
    XtCategory,
    xt_action_key,
)
from timesio.protocol.codec import decode_packet
from timesio.protocol.handlers import (
    MessageViewedBody,
    QuestTaskUpdateBody,
    build_world_router,
    party_router,
)
from timesio.protocol.packets import PartyCookiePacket, PartyQuestUpdatePacket
from timesio.protocol.router import HandlerDeps, body_from_packet


def _player(pid: int, **kwargs: object) -> PlayerRuntime:
    kwargs.setdefault("nickname", f"p{pid}")
    return PlayerRuntime(penguin_id=pid, **kwargs)  # type: ignore[arg-type]


def test_party_action_keys_and_bodies() -> None:
    assert xt_action_key(XtCategory.PARTY, PartyAction.GET_PARTY_COOKIE) == (
        "party#partycookie"
    )
    assert xt_action_key(XtCategory.PARTY, PartyAction.MESSAGE_VIEWED) == (
        "party#msgviewed"
    )
    assert xt_action_key(XtCategory.PARTY, PartyAction.COMMUNICATOR_MESSAGE_VIEWED) == (
        "party#qcmsgviewed"
    )
    assert xt_action_key(XtCategory.PARTY, PartyAction.QUEST_TASK_COMPLETE) == (
        "party#qtaskcomplete"
    )
    assert xt_action_key(XtCategory.PARTY, PartyAction.QUEST_TASK_UPDATE) == (
        "party#qtupdate"
    )
    assert party_router.resolve_action(PartyAction.GET_PARTY_COOKIE) == (
        "party#partycookie"
    )
    assert XtCategory.PARTY.value == "party"

    body = body_from_packet(
        MessageViewedBody,
        decode_packet("%xt%party%msgviewed%-1%2%"),
    )
    assert body == MessageViewedBody(message_index=2)

    update = body_from_packet(
        QuestTaskUpdateBody,
        decode_packet("%xt%party%qtupdate%-1%7%"),
    )
    assert update == QuestTaskUpdateBody(coins=7)


def test_party_router_mounts_on_world_router() -> None:
    router = build_world_router()
    assert party_router.prefix is XtCategory.PARTY
    keys = {key for (_phase, key) in router._handlers}  # noqa: SLF001
    assert "party#partycookie" in keys
    assert "party#msgviewed" in keys
    assert "party#qcmsgviewed" in keys
    assert "party#qtaskcomplete" in keys
    assert "party#qtupdate" in keys


@pytest.mark.asyncio
async def test_party_cookie_and_quest_handlers_as2_and_as3() -> None:
    router = build_world_router()
    for capability in (Capability.AS2, Capability.AS3):
        economy_store = MemoryEconomyStore()
        economy = EconomyService(store=economy_store)
        engine = WorldEngine(world_id="1", capacity=50, economy=economy)
        assert engine.party is not None
        session = memory_session(
            f"s-{capability.value}",
            _player(10 + (0 if capability is Capability.AS2 else 1), capability=capability),
        )
        await engine.attach_session(session, session.player)  # type: ignore[arg-type]
        await engine.rooms.join(session, 100)
        session.phase = ConnectionPhase.WORLD
        session.outbound.clear()

        ok = await router.dispatch(
            ConnectionPhase.WORLD,
            decode_packet("%xt%party%partycookie%-1%"),
            HandlerDeps().bind(session, engine),
            session=session,
        )
        assert ok is True
        expected_cookie = PartyCookiePacket(
            cookie_json=PartyCookie.default().wire_json(),
            room_id=1,
        ).encode()
        assert expected_cookie in session.outbound

        session.outbound.clear()
        ok_msg = await router.dispatch(
            ConnectionPhase.WORLD,
            decode_packet("%xt%party%msgviewed%-1%0%"),
            HandlerDeps().bind(session, engine),
            session=session,
        )
        assert ok_msg is True
        cookie = await engine.party.store.get(session.player.penguin_id)  # type: ignore[union-attr]
        assert cookie is not None
        assert cookie.msg_viewed[0] == 1

        ok_qc = await router.dispatch(
            ConnectionPhase.WORLD,
            decode_packet("%xt%party%qcmsgviewed%-1%2%"),
            HandlerDeps().bind(session, engine),
            session=session,
        )
        assert ok_qc is True
        cookie = await engine.party.store.get(session.player.penguin_id)  # type: ignore[union-attr]
        assert cookie is not None
        assert cookie.communicator_msg[2] == 1

        ok_task = await router.dispatch(
            ConnectionPhase.WORLD,
            decode_packet("%xt%party%qtaskcomplete%-1%4%"),
            HandlerDeps().bind(session, engine),
            session=session,
        )
        assert ok_task is True
        cookie = await engine.party.store.get(session.player.penguin_id)  # type: ignore[union-attr]
        assert cookie is not None
        assert cookie.quest_task_status[4] == 1

        session.outbound.clear()
        ok_coins = await router.dispatch(
            ConnectionPhase.WORLD,
            decode_packet("%xt%party%qtupdate%-1%99%"),
            HandlerDeps().bind(session, engine),
            session=session,
        )
        assert ok_coins is True
        assert (
            PartyQuestUpdatePacket(coins=QUEST_COIN_CAP, room_id=1).encode()
            in session.outbound
        )
        assert await economy.balance(session.player.penguin_id) == QUEST_COIN_CAP  # type: ignore[union-attr]
