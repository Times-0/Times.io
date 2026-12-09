"""Stamp book cover XT handlers: ``st#gsbcd`` / ``st#ssbcd``."""

from __future__ import annotations

import pytest

from timesio.domain.inventory import InventoryService, ItemCatalogEntry, MemoryInventoryStore
from timesio.domain.player import PlayerRuntime
from timesio.domain.session import memory_session
from timesio.domain.stamp import MemoryStampStore, StampCatalogEntry, StampService
from timesio.domain.stamp_cover import (
    MemoryStampCoverStore,
    StampCoverPlacement,
    StampCoverService,
)
from timesio.domain.world import WorldEngine
from timesio.enums import (
    Capability,
    ConnectionPhase,
    ItemKind,
    StampAction,
    StampCoverPlacementKind,
    XtCategory,
    xt_action_key,
)
from timesio.protocol.codec import decode_packet
from timesio.protocol.handlers import GetStampBookCoverBody, build_world_router, stamp_router
from timesio.protocol.packets import GetStampBookCoverPacket, SetStampBookCoverPacket
from timesio.protocol.router import HandlerDeps, body_from_packet


def _player(pid: int, **kwargs: object) -> PlayerRuntime:
    kwargs.setdefault("nickname", f"p{pid}")
    return PlayerRuntime(penguin_id=pid, **kwargs)  # type: ignore[arg-type]


def _engine() -> WorldEngine:
    stamps = StampService(store=MemoryStampStore())
    stamps.bind_catalog(
        [
            StampCatalogEntry(id=14, category_id=1, name="easy"),
            StampCatalogEntry(id=22, category_id=1, name="medium"),
        ]
    )
    inventory = InventoryService(store=MemoryInventoryStore())
    inventory.bind_catalog(
        [
            ItemCatalogEntry(id=700, kind=ItemKind.FLAG, name="pin"),
            ItemCatalogEntry(id=800, kind=ItemKind.AWARD, name="award"),
        ]
    )
    covers = StampCoverService(
        store=MemoryStampCoverStore(),
        stamps=stamps,
        inventory=inventory,
    )
    return WorldEngine(
        world_id="1",
        capacity=50,
        stamps=stamps,
        inventory=inventory,
        stamp_covers=covers,
    )


def test_cover_action_keys_and_body() -> None:
    assert (
        xt_action_key(XtCategory.STAMP, StampAction.GET_STAMP_BOOK_COVER) == "st#gsbcd"
    )
    assert (
        xt_action_key(XtCategory.STAMP, StampAction.SET_STAMP_BOOK_COVER) == "st#ssbcd"
    )

    body = body_from_packet(
        GetStampBookCoverBody,
        decode_packet("%xt%st%gsbcd%-1%7%"),
    )
    assert isinstance(body, GetStampBookCoverBody)
    assert body.penguin_id == 7


def test_cover_packets_encode() -> None:
    assert (
        GetStampBookCoverPacket().encode()
        == "%xt%gsbcd%-1%1%1%0%1%"
    )
    assert (
        GetStampBookCoverPacket(
            color=2,
            highlight=3,
            pattern=1,
            icon=4,
            placements=("0|14|10|20|45|1", "1|700|100|200|0|2"),
        ).encode()
        == "%xt%gsbcd%-1%2%3%1%4%0|14|10|20|45|1%1|700|100|200|0|2%"
    )
    assert SetStampBookCoverPacket().encode() == "%xt%ssbcd%-1%success%"


def test_cover_router_mounts_on_world_router() -> None:
    router = build_world_router()
    assert stamp_router.prefix is XtCategory.STAMP
    keys = {key for (_phase, key) in router._handlers}  # noqa: SLF001
    assert "st#gsbcd" in keys
    assert "st#ssbcd" in keys


@pytest.mark.asyncio
async def test_get_set_cover_as2_as3() -> None:
    for capability in (Capability.AS2, Capability.AS3):
        engine = _engine()
        assert engine.stamps is not None
        assert engine.inventory is not None
        assert engine.stamp_covers is not None

        await engine.stamps.earn(1, 14)
        await engine.inventory.store.add_owned(1, 700)

        player = _player(1, capability=capability)
        session = memory_session(f"s-{capability.value}", player)
        await engine.attach_session(session, player)
        session.phase = ConnectionPhase.WORLD
        router = build_world_router()
        deps = HandlerDeps().bind(session, engine)

        ok = await router.dispatch(
            ConnectionPhase.WORLD,
            decode_packet("%xt%st%gsbcd%-1%1%"),
            deps,
            session=session,
        )
        assert ok
        assert session.outbound[-1] == GetStampBookCoverPacket().encode()

        session.outbound.clear()
        ok = await router.dispatch(
            ConnectionPhase.WORLD,
            decode_packet(
                "%xt%st%ssbcd%-1%2%5%1%3%0|14|10|20|45|1%1|700|100|200|0|2%"
            ),
            deps,
            session=session,
        )
        assert ok
        assert session.outbound[-1] == SetStampBookCoverPacket().encode()

        session.outbound.clear()
        ok = await router.dispatch(
            ConnectionPhase.WORLD,
            decode_packet("%xt%st%gsbcd%-1%1%"),
            deps,
            session=session,
        )
        assert ok
        assert session.outbound[-1] == GetStampBookCoverPacket(
            color=2,
            highlight=5,
            pattern=1,
            icon=3,
            placements=("0|14|10|20|45|1", "1|700|100|200|0|2"),
        ).encode()


@pytest.mark.asyncio
async def test_set_cover_rejects_unowned_silently() -> None:
    engine = _engine()
    assert engine.stamp_covers is not None
    player = _player(1)
    session = memory_session("s", player)
    await engine.attach_session(session, player)
    session.phase = ConnectionPhase.WORLD
    router = build_world_router()
    deps = HandlerDeps().bind(session, engine)

    ok = await router.dispatch(
        ConnectionPhase.WORLD,
        decode_packet("%xt%st%ssbcd%-1%2%5%1%3%0|14|10|20|45|1%"),
        deps,
        session=session,
    )
    assert ok
    assert session.outbound == []

    cover = await engine.stamp_covers.get(1)
    assert cover.placements == ()
    assert cover.color == 1


@pytest.mark.asyncio
async def test_gsbcd_other_player_cover() -> None:
    engine = _engine()
    assert engine.stamps is not None
    assert engine.stamp_covers is not None
    await engine.stamps.earn(2, 22)
    await engine.stamp_covers.set_cover(
        2,
        color=6,
        highlight=1,
        pattern=0,
        icon=2,
        placements=[
            StampCoverPlacement(
                kind=StampCoverPlacementKind.STAMP,
                ref_id=22,
                x=1,
                y=2,
                rotation=0,
                depth=1,
            )
        ],
    )

    owner = _player(1)
    session = memory_session("s", owner)
    await engine.attach_session(session, owner)
    session.phase = ConnectionPhase.WORLD
    router = build_world_router()
    deps = HandlerDeps().bind(session, engine)

    ok = await router.dispatch(
        ConnectionPhase.WORLD,
        decode_packet("%xt%st%gsbcd%-1%2%"),
        deps,
        session=session,
    )
    assert ok
    assert session.outbound[-1] == GetStampBookCoverPacket(
        color=6,
        highlight=1,
        pattern=0,
        icon=2,
        placements=("0|22|1|2|0|1",),
    ).encode()
