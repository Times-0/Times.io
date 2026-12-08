"""EconomyService ledger + balance cache."""

from __future__ import annotations

import pytest

from timesio.domain.economy import EconomyService, MemoryEconomyStore
from timesio.enums import CoinLedgerReason
from timesio.errors import InsufficientFundsError, WireError


@pytest.mark.asyncio
async def test_credit_updates_balance_and_ledger() -> None:
    store = MemoryEconomyStore()
    economy = EconomyService(store=store)

    entry = await economy.credit(1, 50, reason=CoinLedgerReason.STARTER_GRANT)
    assert entry.balance_after == 50
    assert entry.reason is CoinLedgerReason.STARTER_GRANT
    assert await economy.balance(1) == 50
    assert len(store.ledger) == 1


@pytest.mark.asyncio
async def test_debit_and_insufficient_funds() -> None:
    store = MemoryEconomyStore()
    economy = EconomyService(store=store)
    await economy.credit(2, 25, reason=CoinLedgerReason.ADMIN_ADJUST)

    entry = await economy.debit(2, 10, reason=CoinLedgerReason.PURCHASE)
    assert entry.delta == -10
    assert entry.balance_after == 15
    assert await economy.balance(2) == 15

    with pytest.raises(InsufficientFundsError) as exc:
        await economy.debit(2, 100, reason=CoinLedgerReason.PURCHASE)
    assert exc.value.wire is WireError.INSUFFICIENT_FUNDS
    assert exc.value.balance == 15
    assert await economy.balance(2) == 15


@pytest.mark.asyncio
async def test_credit_debit_reject_non_positive() -> None:
    economy = EconomyService(store=MemoryEconomyStore())
    with pytest.raises(ValueError):
        await economy.credit(1, 0, reason=CoinLedgerReason.OTHER)
    with pytest.raises(ValueError):
        await economy.debit(1, -1, reason=CoinLedgerReason.OTHER)
