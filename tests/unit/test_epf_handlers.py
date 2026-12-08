"""EPF / PSA spy-phone XT handlers (`f#`)."""

from __future__ import annotations

import pytest

from timesio.content.definitions import ItemDefinition
from timesio.domain.epf import FIELD_OP_COMPLETION_MEDALS, EpfService, MemoryEpfStore
from timesio.domain.inventory import InventoryService, MemoryInventoryStore
from timesio.domain.player import PlayerRuntime
from timesio.domain.session import memory_session
from timesio.domain.world import WorldEngine
from timesio.enums import (
    Capability,
    ConnectionPhase,
    EpfAction,
    ItemKind,
    XtCategory,
    xt_action_key,
)
from timesio.protocol.codec import decode_packet
from timesio.protocol.handlers import (
    AddEpfItemBody,
    SetFieldOpStatusBody,
    build_world_router,
    epf_router,
)
from timesio.protocol.packets import (
    AddEpfItemPacket,
    GetAgentPointsPacket,
    GetAgentStatusPacket,
    GetEpfMessagesPacket,
    GetFieldOpStatusPacket,
    JoinServerPacket,
    SetAgentStatusPacket,
    SetFieldOpStatusPacket,
    SpyPhonePacket,
)
from timesio.protocol.router import HandlerDeps, body_from_packet


def _player(pid: int, **kwargs: object) -> PlayerRuntime:
    kwargs.setdefault("nickname", f"p{pid}")
    return PlayerRuntime(penguin_id=pid, **kwargs)  # type: ignore[arg-type]


def _engine() -> WorldEngine:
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
    epf = EpfService(store=MemoryEpfStore(), inventory=inventory)
    return WorldEngine(world_id="1", capacity=50, inventory=inventory, epf=epf)


def test_epf_action_keys_and_bodies() -> None:
    assert xt_action_key(XtCategory.EPF, EpfAction.GET_AGENT_STATUS) == "f#epfga"
    assert xt_action_key(XtCategory.EPF, EpfAction.SET_AGENT_STATUS) == "f#epfsa"
    assert xt_action_key(XtCategory.EPF, EpfAction.GET_AGENT_POINTS) == "f#epfgr"
    assert xt_action_key(XtCategory.EPF, EpfAction.GET_FIELD_OP_STATUS) == "f#epfgf"
    assert xt_action_key(XtCategory.EPF, EpfAction.SET_FIELD_OP_STATUS) == "f#epfsf"
    assert xt_action_key(XtCategory.EPF, EpfAction.ADD_EPF_ITEM) == "f#epfai"
    assert xt_action_key(XtCategory.EPF, EpfAction.GET_COM_MESSAGES) == "f#epfgm"
    assert xt_action_key(XtCategory.EPF, EpfAction.SPY_PHONE) == "f#spy"

    body = body_from_packet(SetFieldOpStatusBody, decode_packet("%xt%f%epfsf%-1%1%"))
    assert isinstance(body, SetFieldOpStatusBody)
    assert body.status == 1

    buy = body_from_packet(AddEpfItemBody, decode_packet("%xt%f%epfai%-1%430%"))
    assert isinstance(buy, AddEpfItemBody)
    assert buy.item_id == 430


def test_epf_packets_encode() -> None:
    assert GetAgentStatusPacket(is_agent=1).encode() == "%xt%epfga%-1%1%"
    assert SetAgentStatusPacket().encode() == "%xt%epfsa%-1%1%"
    assert GetAgentPointsPacket(career_medals=4, agent_medals=2).encode() == (
        "%xt%epfgr%-1%4%2%"
    )
    assert GetFieldOpStatusPacket(status=0).encode() == "%xt%epfgf%-1%0%"
    assert SetFieldOpStatusPacket(status=2).encode() == "%xt%epfsf%-1%2%"
    assert AddEpfItemPacket(agent_medals=3).encode() == "%xt%epfai%-1%3%"
    assert GetEpfMessagesPacket(has_unread=0).encode() == "%xt%epfgm%-1%0%"
    assert GetEpfMessagesPacket(
        has_unread=1,
        messages=("hi|1|2",),
    ).encode() == "%xt%epfgm%-1%1%hi|1|2%"
    assert SpyPhonePacket().encode() == "%xt%spy%-1%1%"


def test_epf_router_mounts_on_world_router() -> None:
    router = build_world_router()
    assert epf_router.prefix is XtCategory.EPF
    keys = {key for (_phase, key) in router._handlers}  # noqa: SLF001
    assert "f#epfga" in keys
    assert "f#epfsa" in keys
    assert "f#epfgr" in keys
    assert "f#epfgf" in keys
    assert "f#epfsf" in keys
    assert "f#epfai" in keys
    assert "f#epfgm" in keys
    assert "f#spy" in keys


@pytest.mark.asyncio
async def test_agent_field_ops_shop_spy_as2_as3() -> None:
    for capability in (Capability.AS2, Capability.AS3):
        engine = _engine()
        assert engine.epf is not None
        player = _player(1, capability=capability)
        session = memory_session(f"s-{capability.value}", player)
        await engine.attach_session(session, player)
        session.phase = ConnectionPhase.WORLD
        router = build_world_router()
        deps = HandlerDeps().bind(session, engine)

        ok = await router.dispatch(
            ConnectionPhase.WORLD,
            decode_packet("%xt%f%epfga%-1%"),
            deps,
            session=session,
        )
        assert ok
        assert session.outbound[-1] == "%xt%epfga%-1%0%"

        ok = await router.dispatch(
            ConnectionPhase.WORLD,
            decode_packet("%xt%f%epfsa%-1%"),
            deps,
            session=session,
        )
        assert ok
        assert session.outbound[-1] == "%xt%epfsa%-1%1%"
        assert player.is_agent

        ok = await router.dispatch(
            ConnectionPhase.WORLD,
            decode_packet("%xt%f%epfgf%-1%"),
            deps,
            session=session,
        )
        assert ok
        assert session.outbound[-1] == "%xt%epfgf%-1%0%"

        ok = await router.dispatch(
            ConnectionPhase.WORLD,
            decode_packet("%xt%f%epfsf%-1%1%"),
            deps,
            session=session,
        )
        assert ok
        assert session.outbound[-1] == "%xt%epfsf%-1%1%"

        ok = await router.dispatch(
            ConnectionPhase.WORLD,
            decode_packet("%xt%f%epfsf%-1%2%"),
            deps,
            session=session,
        )
        assert ok
        assert session.outbound[-1] == "%xt%epfsf%-1%2%"

        ok = await router.dispatch(
            ConnectionPhase.WORLD,
            decode_packet("%xt%f%epfgr%-1%"),
            deps,
            session=session,
        )
        assert ok
        assert session.outbound[-1] == (
            f"%xt%epfgr%-1%{FIELD_OP_COMPLETION_MEDALS}%{FIELD_OP_COMPLETION_MEDALS}%"
        )

        ok = await router.dispatch(
            ConnectionPhase.WORLD,
            decode_packet("%xt%f%epfai%-1%430%"),
            deps,
            session=session,
        )
        assert ok
        remaining = FIELD_OP_COMPLETION_MEDALS - 2
        assert session.outbound[-1] == f"%xt%epfai%-1%{remaining}%"
        assert 430 in player.inventory

        await engine.epf.seed_com_messages([("Briefing", 10)])
        ok = await router.dispatch(
            ConnectionPhase.WORLD,
            decode_packet("%xt%f%epfgm%-1%"),
            deps,
            session=session,
        )
        assert ok
        assert session.outbound[-1].startswith("%xt%epfgm%-1%1%Briefing|")

        ok = await router.dispatch(
            ConnectionPhase.WORLD,
            decode_packet("%xt%f%spy%-1%"),
            deps,
            session=session,
        )
        assert ok
        assert session.outbound[-1] == "%xt%spy%-1%1%"


@pytest.mark.asyncio
async def test_join_server_includes_agent_flag() -> None:
    engine = _engine()
    assert engine.epf is not None
    await engine.epf.activate_agent(5)
    player = _player(5)
    session = memory_session("join-agent", player)
    await engine.attach_session(session, player)
    assert player.is_agent
    packets = await engine.join_server(session)
    assert packets[0] == JoinServerPacket(penguin_id=5, agent=1).encode()


@pytest.mark.asyncio
async def test_spy_phone_silent_for_non_agent() -> None:
    engine = _engine()
    player = _player(8)
    session = memory_session("no-agent", player)
    await engine.attach_session(session, player)
    session.phase = ConnectionPhase.WORLD
    router = build_world_router()
    deps = HandlerDeps().bind(session, engine)
    before = len(session.outbound)
    ok = await router.dispatch(
        ConnectionPhase.WORLD,
        decode_packet("%xt%f%spy%-1%"),
        deps,
        session=session,
    )
    assert ok
    assert len(session.outbound) == before
