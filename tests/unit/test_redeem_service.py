"""Redemption code domain service."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest

from timesio.content.definitions import ItemDefinition
from timesio.domain.economy import EconomyService, MemoryEconomyStore
from timesio.domain.inventory import InventoryService, MemoryInventoryStore
from timesio.domain.redeem import (
    TREASURE_UNLOCK_COUNT,
    CatalogPreviewResult,
    MemoryRedeemStore,
    RedeemCodeDefinition,
    RedeemError,
    RedeemService,
    StandardRedeemResult,
)
from timesio.enums import ItemKind, RedeemCodeType
from timesio.errors import WireError


def _service() -> RedeemService:
    inventory = InventoryService(store=MemoryInventoryStore())
    inventory.bind_catalog(
        [
            ItemDefinition(id=100, name="Hat", kind=ItemKind.HEAD, cost=0),
            ItemDefinition(id=200, name="Scarf", kind=ItemKind.NECK, cost=0),
            ItemDefinition(id=300, name="Treasure", kind=ItemKind.HAND, cost=0),
        ]
    )
    economy = EconomyService(store=MemoryEconomyStore())
    return RedeemService(
        store=MemoryRedeemStore(),
        inventory=inventory,
        economy=economy,
    )


@pytest.mark.asyncio
async def test_standard_redeem_grants_items_and_coins() -> None:
    service = _service()
    await service.seed_codes(
        [
            RedeemCodeDefinition(
                id=1,
                code="FREEHAT",
                type=RedeemCodeType.STANDARD,
                coins=250,
                item_ids=(100, 200),
            )
        ]
    )
    result = await service.redeem_code(7, "freehat")
    assert isinstance(result, StandardRedeemResult)
    assert result.code_type is RedeemCodeType.STANDARD
    assert result.item_ids == (100, 200)
    assert result.coins == 250
    assert await service.inventory.owns(7, 100)  # type: ignore[union-attr]
    assert await service.economy.balance(7) == 250  # type: ignore[union-attr]

    with pytest.raises(RedeemError) as exc:
        await service.redeem_code(7, "FREEHAT")
    assert exc.value.wire is WireError.REDEEM_CODE_USED


@pytest.mark.asyncio
async def test_invalid_expired_and_max_uses() -> None:
    service = _service()
    await service.seed_codes(
        [
            RedeemCodeDefinition(id=1, code="GONE", is_active=False),
            RedeemCodeDefinition(
                id=2,
                code="OLD",
                expires_at=datetime.now(UTC) - timedelta(days=1),
            ),
            RedeemCodeDefinition(id=3, code="ONCE", max_uses=1, coins=10),
        ]
    )
    with pytest.raises(RedeemError) as missing:
        await service.redeem_code(1, "NOPE")
    assert missing.value.wire is WireError.REDEEM_CODE_INVALID

    with pytest.raises(RedeemError) as inactive:
        await service.redeem_code(1, "GONE")
    assert inactive.value.wire is WireError.REDEEM_CODE_INVALID

    with pytest.raises(RedeemError) as expired:
        await service.redeem_code(1, "OLD")
    assert expired.value.wire is WireError.REDEEM_CODE_EXPIRED

    await service.redeem_code(1, "ONCE")
    with pytest.raises(RedeemError) as exhausted:
        await service.redeem_code(2, "ONCE")
    assert exhausted.value.wire is WireError.REDEEM_CODE_USED


@pytest.mark.asyncio
async def test_catalog_preview_and_cart() -> None:
    service = _service()
    await service.seed_codes(
        [
            RedeemCodeDefinition(
                id=9,
                code="BOOK1",
                type=RedeemCodeType.CATALOG,
                item_ids=(100,),
            )
        ]
    )
    preview = await service.redeem_code(3, "BOOK1", owned_item_ids=set())
    assert isinstance(preview, CatalogPreviewResult)
    assert preview.unlock_count == TREASURE_UNLOCK_COUNT
    assert "item100,1" in preview.award_tokens
    assert await service.inventory.owns(3, 100)  # type: ignore[union-attr]

    cart = await service.redeem_catalog_cart(3, "BOOK1", ["300", "c1"])
    assert cart.item_ids == (300,)
    assert cart.coins == 500
    assert await service.inventory.owns(3, 300)  # type: ignore[union-attr]
    assert await service.economy.balance(3) == 500  # type: ignore[union-attr]

    with pytest.raises(RedeemError):
        await service.redeem_catalog_cart(3, "BOOK1", ["300"])


@pytest.mark.asyncio
async def test_join_lists_redeemed_books() -> None:
    store = MemoryRedeemStore()
    service = RedeemService(store=store)
    await store.mark_book_redeemed(4, 23)
    await store.mark_book_redeemed(4, 7)
    result = await service.join(4, is_member=True)
    assert result.redeemed_book_ids == (7, 23)
    assert result.is_member is True
