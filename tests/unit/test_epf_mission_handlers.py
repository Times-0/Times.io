"""EPF mission entry XT stubs (`f#epfgrantreward`, `z#zr` / `z#zc` / `z#epfsf`)."""

from __future__ import annotations

import re

import pytest

from timesio.content.definitions import ItemDefinition
from timesio.domain.epf import (
    SPY_DRILL_REWARD_CAP,
    SYSTEM_DEFENDER_REWARD_CAP,
    EpfService,
    MemoryEpfStore,
)
from timesio.domain.inventory import InventoryService, MemoryInventoryStore
from timesio.domain.player import PlayerRuntime
from timesio.domain.session import memory_session
from timesio.domain.stamp import MemoryStampStore, StampCatalogEntry, StampService
from timesio.domain.world import WorldEngine
from timesio.enums import (
    Capability,
    ConnectionPhase,
    EpfAction,
    EpfMedalCheckCode,
    ItemKind,
    WaddleAction,
    XtCategory,
    xt_action_key,
)
from timesio.protocol.codec import decode_packet
from timesio.protocol.handlers import (
    CheckEpfMedalBody,
    CompleteSpyDrillBody,
    GrantEpfRewardBody,
    build_world_router,
    epf_router,
    waddle_router,
)
from timesio.protocol.packets import CheckEpfMedalPacket, GetSpyDrillsPacket
from timesio.protocol.router import HandlerDeps, body_from_packet


def _player(pid: int, **kwargs: object) -> PlayerRuntime:
    kwargs.setdefault("nickname", f"p{pid}")
    return PlayerRuntime(penguin_id=pid, **kwargs)  # type: ignore[arg-type]


def _engine(*, with_stamps: bool = True) -> WorldEngine:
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
    stamps = None
    if with_stamps:
        stamps = StampService(store=MemoryStampStore())
        stamps.bind_catalog(
            [
                StampCatalogEntry(id=14, category_id=1, name="Bug Overload"),
            ]
        )
    return WorldEngine(
        world_id="1",
        capacity=50,
        inventory=inventory,
        epf=epf,
        stamps=stamps,
    )


def test_mission_action_keys_and_bodies() -> None:
    assert xt_action_key(XtCategory.EPF, EpfAction.GRANT_REWARD) == "f#epfgrantreward"
    assert xt_action_key(XtCategory.WADDLE, WaddleAction.GET_SPY_DRILLS) == "z#zr"
    assert xt_action_key(XtCategory.WADDLE, WaddleAction.COMPLETE_SPY_DRILL) == "z#zc"
    assert xt_action_key(XtCategory.WADDLE, WaddleAction.CHECK_EPF_MEDAL) == "z#epfsf"

    grant = body_from_packet(
        GrantEpfRewardBody,
        decode_packet("%xt%f%epfgrantreward%-1%12%"),
    )
    assert isinstance(grant, GrantEpfRewardBody)
    assert grant.medals == 12

    complete = body_from_packet(
        CompleteSpyDrillBody,
        decode_packet("%xt%z%zc%-1%4%"),
    )
    assert isinstance(complete, CompleteSpyDrillBody)
    assert complete.medals == 4

    check = body_from_packet(
        CheckEpfMedalBody,
        decode_packet("%xt%z%epfsf%-1%14%"),
    )
    assert isinstance(check, CheckEpfMedalBody)
    assert check.stamp_id == 14


def test_mission_packets_encode() -> None:
    assert GetSpyDrillsPacket(drills_token="1,2,3", difficulty=4).encode() == (
        "%xt%zr%-1%1,2,3%4%"
    )
    assert CheckEpfMedalPacket(code=EpfMedalCheckCode.NOT_AN_AGENT.value).encode() == (
        "%xt%epfsf%-1%naa%"
    )
    assert CheckEpfMedalPacket(
        code=EpfMedalCheckCode.NO_EARNED_MEDAL.value,
        stamp_id=14,
    ).encode() == "%xt%epfsf%-1%nem%14%"
    assert CheckEpfMedalPacket(
        code=EpfMedalCheckCode.ALREADY_HAS_MEDAL.value,
    ).encode() == "%xt%epfsf%-1%ahm%"


def test_mission_handlers_mount_on_world_router() -> None:
    router = build_world_router()
    assert epf_router.prefix is XtCategory.EPF
    assert waddle_router.prefix is XtCategory.WADDLE
    keys = {key for (_phase, key) in router._handlers}  # noqa: SLF001
    assert "f#epfgrantreward" in keys
    assert "z#zr" in keys
    assert "z#zc" in keys
    assert "z#epfsf" in keys


@pytest.mark.asyncio
async def test_system_defender_grant_and_spy_drills_as2_as3() -> None:
    for capability in (Capability.AS2, Capability.AS3):
        engine = _engine()
        assert engine.epf is not None
        player = _player(1, capability=capability)
        session = memory_session(f"mission-{capability.value}", player)
        await engine.attach_session(session, player)
        session.phase = ConnectionPhase.WORLD
        router = build_world_router()
        deps = HandlerDeps().bind(session, engine)

        before = len(session.outbound)
        ok = await router.dispatch(
            ConnectionPhase.WORLD,
            decode_packet("%xt%f%epfgrantreward%-1%10%"),
            deps,
            session=session,
        )
        assert ok
        assert len(session.outbound) == before

        await engine.epf.activate_agent(1)
        player.is_agent = True

        ok = await router.dispatch(
            ConnectionPhase.WORLD,
            decode_packet("%xt%f%epfgrantreward%-1%100%"),
            deps,
            session=session,
        )
        assert ok
        assert session.outbound[-1] == (
            f"%xt%epfgr%-1%{SYSTEM_DEFENDER_REWARD_CAP}%{SYSTEM_DEFENDER_REWARD_CAP}%"
        )

        ok = await router.dispatch(
            ConnectionPhase.WORLD,
            decode_packet("%xt%z%zr%-1%"),
            deps,
            session=session,
        )
        assert ok
        match = re.fullmatch(
            r"%xt%zr%-1%(\d+),(\d+),(\d+)%([1-6])%",
            session.outbound[-1],
        )
        assert match is not None
        assert len({match.group(1), match.group(2), match.group(3)}) == 3

        before = len(session.outbound)
        ok = await router.dispatch(
            ConnectionPhase.WORLD,
            decode_packet("%xt%z%zc%-1%99%"),
            deps,
            session=session,
        )
        assert ok
        assert len(session.outbound) == before
        career, medals = await engine.epf.get_points(1)
        assert career == SYSTEM_DEFENDER_REWARD_CAP + SPY_DRILL_REWARD_CAP
        assert medals == SYSTEM_DEFENDER_REWARD_CAP + SPY_DRILL_REWARD_CAP


@pytest.mark.asyncio
async def test_medal_check_naa_nem_ahm() -> None:
    engine = _engine()
    assert engine.epf is not None
    assert engine.stamps is not None
    player = _player(9, capability=Capability.AS3)
    session = memory_session("medal-check", player)
    await engine.attach_session(session, player)
    session.phase = ConnectionPhase.WORLD
    router = build_world_router()
    deps = HandlerDeps().bind(session, engine)

    ok = await router.dispatch(
        ConnectionPhase.WORLD,
        decode_packet("%xt%z%epfsf%-1%14%"),
        deps,
        session=session,
    )
    assert ok
    assert session.outbound[-1] == "%xt%epfsf%-1%naa%"

    await engine.epf.activate_agent(9)
    player.is_agent = True
    ok = await router.dispatch(
        ConnectionPhase.WORLD,
        decode_packet("%xt%z%epfsf%-1%14%"),
        deps,
        session=session,
    )
    assert ok
    assert session.outbound[-1] == "%xt%epfsf%-1%nem%14%"

    await engine.stamps.earn(9, 14)
    ok = await router.dispatch(
        ConnectionPhase.WORLD,
        decode_packet("%xt%z%epfsf%-1%14%"),
        deps,
        session=session,
    )
    assert ok
    assert session.outbound[-1] == "%xt%epfsf%-1%ahm%"


@pytest.mark.asyncio
async def test_spy_drills_silent_for_non_agent() -> None:
    engine = _engine()
    player = _player(4)
    session = memory_session("no-drills", player)
    await engine.attach_session(session, player)
    session.phase = ConnectionPhase.WORLD
    router = build_world_router()
    deps = HandlerDeps().bind(session, engine)
    before = len(session.outbound)
    ok = await router.dispatch(
        ConnectionPhase.WORLD,
        decode_packet("%xt%z%zr%-1%"),
        deps,
        session=session,
    )
    assert ok
    assert len(session.outbound) == before
