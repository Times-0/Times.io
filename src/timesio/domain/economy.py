"""Coin ledger + cached balance service (ledger is SoR) with ``gtc`` push."""

from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from typing import Protocol

from sqlalchemy.dialects.postgresql import insert as pg_insert

from timesio.domain.session import Session
from timesio.enums import CoinLedgerReason, SyncChannel
from timesio.errors import InsufficientFundsError
from timesio.infra.models.economy import CoinBalance, CoinLedgerEntry
from timesio.infra.postgres import PostgresPort
from timesio.protocol.packets import GetCoinsPacket
from timesio.sync import SyncDispatcher

SessionResolver = Callable[[int], Session | None]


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
class PostgresEconomyStore:
    """Ledger + balance cache on ``coin_ledger`` / ``coin_balances`` (SoR).

    Soft gap: no separate audit actor column on ledger rows yet — ``reason_code``
    remains the typed vocabulary; issuer/admin attribution can land later.
    """

    postgres: PostgresPort

    async def get_balance(self, penguin_id: int) -> int:
        async with self.postgres.session() as session:
            row = await session.get(CoinBalance, penguin_id)
            return 0 if row is None else int(row.balance)

    async def apply_delta(
        self,
        penguin_id: int,
        delta: int,
        reason: CoinLedgerReason,
    ) -> LedgerEntry:
        async with self.postgres.session() as session, session.begin():
            bal = await session.get(
                CoinBalance,
                penguin_id,
                with_for_update=True,
            )
            if bal is None:
                # Ensure a balance row exists even when the penguin is new to economy.
                await session.execute(
                    pg_insert(CoinBalance)
                    .values(penguin_id=penguin_id, balance=0)
                    .on_conflict_do_nothing(index_elements=["penguin_id"])
                )
                bal = await session.get(
                    CoinBalance,
                    penguin_id,
                    with_for_update=True,
                )
            if bal is None:
                raise RuntimeError(f"coin_balances row missing for penguin_id={penguin_id}")
            next_balance = int(bal.balance) + delta
            if next_balance < 0:
                raise InsufficientFundsError(
                    balance=int(bal.balance),
                    required=abs(delta),
                )
            bal.balance = next_balance
            session.add(
                CoinLedgerEntry(
                    penguin_id=penguin_id,
                    delta=delta,
                    reason_code=reason.value,
                )
            )
            return LedgerEntry(
                penguin_id=penguin_id,
                delta=delta,
                reason=reason,
                balance_after=next_balance,
            )


@dataclass
class EconomyService:
    """OOP façade: credit/debit via append-only ledger + cached balance + ``gtc`` push."""

    store: EconomyStore
    sync: SyncDispatcher | None = None
    _resolve_session: SessionResolver | None = field(default=None, repr=False)
    sessions: Mapping[int, Session] | None = None

    def bind_sessions(
        self,
        resolver: SessionResolver | Mapping[int, Session],
    ) -> None:
        """Wire live world sessions so balance mutations can push ``gtc``."""
        if isinstance(resolver, Mapping):
            self.sessions = resolver
            self._resolve_session = None
        else:
            self._resolve_session = resolver
            self.sessions = None

    def session_for(self, penguin_id: int) -> Session | None:
        if self._resolve_session is not None:
            return self._resolve_session(penguin_id)
        if self.sessions is not None:
            return self.sessions.get(penguin_id)
        return None

    async def balance(self, penguin_id: int) -> int:
        return await self.store.get_balance(penguin_id)

    async def credit(
        self,
        penguin_id: int,
        amount: int,
        *,
        reason: CoinLedgerReason,
        push: bool = True,
    ) -> LedgerEntry:
        if amount <= 0:
            raise ValueError("credit amount must be positive")
        entry = await self.store.apply_delta(penguin_id, amount, reason)
        await self._after_change(penguin_id, entry.balance_after, push=push)
        return entry

    async def debit(
        self,
        penguin_id: int,
        amount: int,
        *,
        reason: CoinLedgerReason,
        push: bool = True,
    ) -> LedgerEntry:
        if amount <= 0:
            raise ValueError("debit amount must be positive")
        current = await self.store.get_balance(penguin_id)
        if current < amount:
            raise InsufficientFundsError(balance=current, required=amount)
        entry = await self.store.apply_delta(penguin_id, -amount, reason)
        await self._after_change(penguin_id, entry.balance_after, push=push)
        return entry

    async def push_balance(
        self,
        penguin_id: int,
        coins: int | None = None,
    ) -> GetCoinsPacket | None:
        """Send ``GetCoinsPacket`` to an online session (no-op if offline)."""
        session = self.session_for(penguin_id)
        if session is None or session.closed:
            return None
        balance = coins if coins is not None else await self.store.get_balance(penguin_id)
        room_id = -1
        if session.player is not None and session.player.room_id is not None:
            room_id = session.player.room_id
        packet = GetCoinsPacket(coins=balance, room_id=room_id)
        await session.write(packet)
        return packet

    async def _after_change(self, penguin_id: int, balance: int, *, push: bool) -> None:
        """Events-mode publish (handler pushes) or direct ``gtc`` push."""
        if (
            self.sync is not None
            and self.sync.running
            and self.sync.uses_events
        ):
            await self.sync.publish_invalidate(
                SyncChannel.COINS_CHANGED.value,
                str(penguin_id),
            )
            return
        if push:
            await self.push_balance(penguin_id, balance)


__all__ = [
    "EconomyService",
    "EconomyStore",
    "LedgerEntry",
    "MemoryEconomyStore",
    "PostgresEconomyStore",
    "SessionResolver",
]
