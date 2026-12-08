"""Redemption code XT handlers (`red#rjs` / `rsc` / `rscrt`) — AS2 + AS3."""

from __future__ import annotations

import pytest

from timesio.content.definitions import ItemDefinition
from timesio.domain.economy import EconomyService, MemoryEconomyStore
from timesio.domain.inventory import InventoryService, MemoryInventoryStore
from timesio.domain.player import PlayerRuntime
from timesio.domain.redeem import (
    TREASURE_UNLOCK_COUNT,
    MemoryRedeemStore,
    RedeemCodeDefinition,
    RedeemService,
)
from timesio.domain.session import memory_session
from timesio.domain.world import WorldEngine
from timesio.enums import (
    Capability,
    ConnectionPhase,
    ItemKind,
    RedeemAction,
    RedeemCodeType,
    XtCategory,
    xt_action_key,
)
from timesio.errors import WireError
from timesio.protocol.codec import decode_packet
from timesio.protocol.handlers import (
    RedeemCatalogCartBody,
    RedeemCodeBody,
    build_world_router,
    redeem_router,
)
from timesio.protocol.packets import (
    JoinRedeemPacket,
    RedeemCatalogCartPacket,
    RedeemCatalogPreviewPacket,
    RedeemCodePacket,
)
from timesio.protocol.router import HandlerDeps, body_from_packet


def _player(pid: int, **kwargs: object) -> PlayerRuntime:
    kwargs.setdefault("nickname", f"p{pid}")
    return PlayerRuntime(penguin_id=pid, **kwargs)  # type: ignore[arg-type]


def _engine() -> WorldEngine:
    inventory = InventoryService(store=MemoryInventoryStore())
    inventory.bind_catalog(
        [
            ItemDefinition(id=100, name="Hat", kind=ItemKind.HEAD, cost=0),
            ItemDefinition(id=200, name="Scarf", kind=ItemKind.NECK, cost=0),
            ItemDefinition(id=300, name="Treasure", kind=ItemKind.HAND, cost=0),
        ]
    )
    economy = EconomyService(store=MemoryEconomyStore())
    redeem = RedeemService(
        store=MemoryRedeemStore(),
        inventory=inventory,
        economy=economy,
    )
    return WorldEngine(
        world_id="1",
        capacity=50,
        inventory=inventory,
        economy=economy,
        redeem=redeem,
    )


def test_redeem_action_keys_and_bodies() -> None:
    assert xt_action_key(XtCategory.REDEEM, RedeemAction.JOIN_REDEEM) == "red#rjs"
    assert xt_action_key(XtCategory.REDEEM, RedeemAction.REDEEM_CODE) == "red#rsc"
    assert xt_action_key(XtCategory.REDEEM, RedeemAction.REDEEM_CATALOG_CART) == "red#rscrt"

    body = body_from_packet(RedeemCodeBody, decode_packet("%xt%red%rsc%-1%FREEHAT%"))
    assert isinstance(body, RedeemCodeBody)
    assert body.code == "FREEHAT"

    cart = body_from_packet(
        RedeemCatalogCartBody,
        decode_packet("%xt%red%rscrt%-1%BOOK1%300,c1%"),
    )
    assert isinstance(cart, RedeemCatalogCartBody)
    assert cart.code == "BOOK1"
    assert cart.choices == "300,c1"


def test_redeem_packets_encode() -> None:
    assert JoinRedeemPacket(redeemed_books="7,23", is_member=1).encode() == (
        "%xt%rjs%-1%7,23%timesio%1%"
    )
    assert RedeemCodePacket(code_type="STANDARD", awards="100,200", coins=250).encode() == (
        "%xt%rsc%-1%STANDARD%100,200%250%"
    )
    assert RedeemCatalogPreviewPacket(
        unlock_count=3,
        owned_ids="100",
        catalog_redeem_count=0,
        has_awards=1,
        awards="item100,1",
    ).encode() == ("%xt%rsc%-1%treasurebook%3%100%0%0%1%item100,1%")
    assert RedeemCatalogCartPacket(awards="300", coins=500).encode() == (
        "%xt%rscrt%-1%300%500%"
    )


def test_redeem_router_mounts_on_world_router() -> None:
    router = build_world_router()
    assert redeem_router.prefix is XtCategory.REDEEM
    keys = {key for (_phase, key) in router._handlers}  # noqa: SLF001
    assert "red#rjs" in keys
    assert "red#rsc" in keys
    assert "red#rscrt" in keys
    assert "r#gtc" in keys


@pytest.mark.asyncio
async def test_join_and_standard_redeem_as2_as3() -> None:
    for capability in (Capability.AS2, Capability.AS3):
        engine = _engine()
        assert engine.redeem is not None
        await engine.redeem.seed_codes(
            [
                RedeemCodeDefinition(
                    id=1,
                    code="FREEHAT",
                    type=RedeemCodeType.STANDARD,
                    coins=100,
                    item_ids=(100,),
                )
            ]
        )
        await engine.redeem.store.mark_book_redeemed(1, 23)
        player = _player(1, capability=capability, is_member=True)
        session = memory_session(f"s-{capability.value}", player)
        await engine.attach_session(session, player)
        session.phase = ConnectionPhase.WORLD
        router = build_world_router()
        deps = HandlerDeps().bind(session, engine)

        ok = await router.dispatch(
            ConnectionPhase.WORLD,
            decode_packet("%xt%red%rjs%-1%"),
            deps,
            session=session,
        )
        assert ok
        assert session.outbound[-1] == "%xt%rjs%-1%23%timesio%1%"

        ok = await router.dispatch(
            ConnectionPhase.WORLD,
            decode_packet("%xt%red%rsc%-1%FREEHAT%"),
            deps,
            session=session,
        )
        assert ok
        assert session.outbound[-1] == "%xt%rsc%-1%STANDARD%100%100%"
        assert 100 in player.inventory

        ok = await router.dispatch(
            ConnectionPhase.WORLD,
            decode_packet("%xt%red%rsc%-1%FREEHAT%"),
            deps,
            session=session,
        )
        assert ok
        assert session.outbound[-1] == WireError.REDEEM_CODE_USED.as_packet().encode()


@pytest.mark.asyncio
async def test_catalog_preview_and_cart_as3() -> None:
    engine = _engine()
    assert engine.redeem is not None
    await engine.redeem.seed_codes(
        [
            RedeemCodeDefinition(
                id=2,
                code="BOOK1",
                type=RedeemCodeType.CATALOG,
                item_ids=(100,),
            )
        ]
    )
    player = _player(2, capability=Capability.AS3)
    session = memory_session("catalog", player)
    await engine.attach_session(session, player)
    session.phase = ConnectionPhase.WORLD
    router = build_world_router()
    deps = HandlerDeps().bind(session, engine)

    ok = await router.dispatch(
        ConnectionPhase.WORLD,
        decode_packet("%xt%red%rsc%-1%BOOK1%"),
        deps,
        session=session,
    )
    assert ok
    assert session.outbound[-1] == (
        f"%xt%rsc%-1%treasurebook%{TREASURE_UNLOCK_COUNT}%100%0%0%1%item100,1%"
    )
    assert 100 in player.inventory

    ok = await router.dispatch(
        ConnectionPhase.WORLD,
        decode_packet("%xt%red%rscrt%-1%BOOK1%300,c1%"),
        deps,
        session=session,
    )
    assert ok
    assert session.outbound[-1] == "%xt%rscrt%-1%300%500%"
    assert 300 in player.inventory


@pytest.mark.asyncio
async def test_unknown_code_error() -> None:
    engine = _engine()
    player = _player(9, capability=Capability.AS2)
    session = memory_session("bad", player)
    await engine.attach_session(session, player)
    session.phase = ConnectionPhase.WORLD
    router = build_world_router()
    deps = HandlerDeps().bind(session, engine)
    ok = await router.dispatch(
        ConnectionPhase.WORLD,
        decode_packet("%xt%red%rsc%-1%NOPE%"),
        deps,
        session=session,
    )
    assert ok
    assert session.outbound[-1] == WireError.REDEEM_CODE_INVALID.as_packet().encode()
