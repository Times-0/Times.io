"""Coin ledger + cached balance service (ledger is SoR)."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Protocol

from timesio.enums import CoinLedgerReason
from timesio.errors import InsufficientFundsError


@dataclass(frozen=True, slots=True)
class LedgerEntry:
    """Append-only coin delta recorded by :class:`EconomyService`."""

    penguin_id: int
    delta: int
    reason: CoinLedgerReason
    balance_after: int


class EconomyStore(Protocol):
    """Persistence port for balances + ledger (Postgres or memory)."""

    async def get_balance(self, penguin_id: int) -> int: ...

    async def apply_delta(
        self,
        penguin_id: int,
        delta: int,
        reason: CoinLedgerReason,
    ) -> LedgerEntry: ...


@dataclass
class MemoryEconomyStore:
    """Process-local economy SoR for unit tests."""

    balances: dict[int, int] = field(default_factory=dict)
    ledger: list[LedgerEntry] = field(default_factory=list)

    async def get_balance(self, penguin_id: int) -> int:
        return self.balances.get(penguin_id, 0)

    async def apply_delta(
        self,
        penguin_id: int,
        delta: int,
        reason: CoinLedgerReason,
    ) -> LedgerEntry:
        next_balance = self.balances.get(penguin_id, 0) + delta
        if next_balance < 0:
            raise InsufficientFundsError(
                balance=self.balances.get(penguin_id, 0),
                required=abs(delta),
            )
        self.balances[penguin_id] = next_balance
        entry = LedgerEntry(
            penguin_id=penguin_id,
            delta=delta,
            reason=reason,
            balance_after=next_balance,
        )
        self.ledger.append(entry)
        return entry


@dataclass
class EconomyService:
    """OOP façade: credit/debit via append-only ledger + cached balance."""

    store: EconomyStore

    async def balance(self, penguin_id: int) -> int:
        return await self.store.get_balance(penguin_id)

    async def credit(
        self,
        penguin_id: int,
        amount: int,
        *,
        reason: CoinLedgerReason,
    ) -> LedgerEntry:
        if amount <= 0:
            raise ValueError("credit amount must be positive")
        return await self.store.apply_delta(penguin_id, amount, reason)

    async def debit(
        self,
        penguin_id: int,
        amount: int,
        *,
        reason: CoinLedgerReason,
    ) -> LedgerEntry:
        if amount <= 0:
            raise ValueError("debit amount must be positive")
        current = await self.store.get_balance(penguin_id)
        if current < amount:
            raise InsufficientFundsError(balance=current, required=amount)
        return await self.store.apply_delta(penguin_id, -amount, reason)
