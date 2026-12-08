"""EconomyService ledger + balance cache + ``gtc`` push + Postgres store."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

import pytest

from timesio.domain.economy import EconomyService, MemoryEconomyStore, PostgresEconomyStore
from timesio.domain.player import PlayerRuntime
from timesio.domain.session import memory_session
from timesio.domain.world import WorldEngine
from timesio.enums import CoinLedgerReason, SyncChannel, SyncMode
from timesio.errors import InsufficientFundsError, WireError
from timesio.sync import SyncDispatcher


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


@pytest.mark.asyncio
async def test_credit_pushes_get_coins_packet() -> None:
    store = MemoryEconomyStore()
    economy = EconomyService(store=store)
    session = memory_session("s", PlayerRuntime(penguin_id=9, nickname="nine", room_id=1))
    economy.bind_sessions({9: session})

    await economy.credit(9, 40, reason=CoinLedgerReason.ADMIN_ADJUST)
    assert "%xt%gtc%1%40%" in session.outbound


@pytest.mark.asyncio
async def test_events_mode_publishes_then_sync_pushes_gtc() -> None:
    sync = SyncDispatcher(mode=SyncMode.EVENTS)
    await sync.start()
    store = MemoryEconomyStore()
    economy = EconomyService(store=store, sync=sync)
    session = memory_session("s", PlayerRuntime(penguin_id=3, nickname="three", room_id=2))
    economy.bind_sessions(lambda pid: session if pid == 3 else None)

    seen: list[tuple[str, str]] = []

    async def on_invalidate(channel: str, payload: str) -> None:
        seen.append((channel, payload))
        await economy.push_balance(int(payload))

    sync.subscribe(on_invalidate)
    await economy.credit(3, 12, reason=CoinLedgerReason.STARTER_GRANT)
    assert seen == [(SyncChannel.COINS_CHANGED.value, "3")]
    assert "%xt%gtc%2%12%" in session.outbound


@pytest.mark.asyncio
async def test_world_db_listen_coins_changed_pushes_gtc() -> None:
    sync = SyncDispatcher(mode=SyncMode.DB_LISTEN)
    await sync.start()
    engine = WorldEngine(world_id="1", capacity=10, sync=sync)
    assert engine.economy is not None
    session = memory_session("a", PlayerRuntime(penguin_id=5, nickname="five", room_id=1))
    await engine.attach_session(session, session.player)  # type: ignore[arg-type]
    await engine.economy.store.apply_delta(5, 77, CoinLedgerReason.ADMIN_ADJUST)  # type: ignore[attr-defined]
    session.outbound.clear()

    await sync.notify_db_change(SyncChannel.COINS_CHANGED.value, "5")
    assert "%xt%gtc%1%77%" in session.outbound


@dataclass
class _FakeResult:
    row: Any = None

    def scalar_one_or_none(self) -> Any:
        return self.row


@dataclass
class _FakeSession:
    balances: dict[int, Any] = field(default_factory=dict)
    ledger: list[Any] = field(default_factory=list)
    added: list[Any] = field(default_factory=list)
    begun: bool = False

    def begin(self) -> _FakeSession:
        return self

    async def __aenter__(self) -> _FakeSession:
        self.begun = True
        return self

    async def __aexit__(self, *args: object) -> None:
        del args

    async def get(self, model: type[Any], key: int, **kwargs: object) -> Any:
        del model, kwargs
        return self.balances.get(key)

    async def execute(self, statement: object) -> _FakeResult:
        del statement
        return _FakeResult()

    def add(self, obj: Any) -> None:
        self.added.append(obj)
        if hasattr(obj, "penguin_id") and hasattr(obj, "balance"):
            self.balances[obj.penguin_id] = obj
        if hasattr(obj, "delta"):
            self.ledger.append(obj)

    async def flush(self) -> None:
        return None


@dataclass
class _FakePostgres:
    session_obj: _FakeSession = field(default_factory=_FakeSession)

    def session(self) -> Any:
        return self

    async def __aenter__(self) -> _FakeSession:
        return self.session_obj

    async def __aexit__(self, *args: object) -> None:
        del args


@pytest.mark.asyncio
async def test_postgres_economy_store_apply_delta() -> None:
    from timesio.infra.models.economy import CoinBalance

    fake = _FakePostgres()
    # Pretend insert-on-conflict then get returns a new balance row.
    bal = CoinBalance(penguin_id=1, balance=0)
    fake.session_obj.balances[1] = bal
    store = PostgresEconomyStore(postgres=fake)  # type: ignore[arg-type]

    entry = await store.apply_delta(1, 25, CoinLedgerReason.STARTER_GRANT)
    assert entry.balance_after == 25
    assert bal.balance == 25
    assert len(fake.session_obj.ledger) == 1
    assert await store.get_balance(1) == 25

    with pytest.raises(InsufficientFundsError):
        await store.apply_delta(1, -100, CoinLedgerReason.PURCHASE)
