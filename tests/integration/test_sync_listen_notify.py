"""Live Postgres LISTEN/NOTIFY for SyncDispatcher (skipped without infra)."""

from __future__ import annotations

import asyncio
import os

import pytest

from timesio.enums import SyncChannel, SyncMode
from timesio.sync import PostgresSyncListenBridge, SyncDispatcher

RUN_LIVE = os.environ.get("TIMESIO_LIVE_INFRA", "").lower() in {"1", "true", "yes"}


pytestmark = pytest.mark.skipif(
    not RUN_LIVE,
    reason="Set TIMESIO_LIVE_INFRA=1 with Postgres available",
)


@pytest.mark.asyncio
async def test_live_postgres_notify_reaches_listener() -> None:
    dsn = os.environ.get(
        "TIMESIO_POSTGRES_DSN",
        "postgresql+asyncpg://timesio:timesio@localhost:5432/timesio",
    )
    bridge = PostgresSyncListenBridge(dsn=dsn)
    dispatcher = SyncDispatcher(mode=SyncMode.DB_LISTEN, listen_bridge=bridge)
    seen: list[tuple[str, str]] = []
    ready = asyncio.Event()

    async def on_invalidate(channel: str, payload: str) -> None:
        seen.append((channel, payload))
        ready.set()

    dispatcher.subscribe(on_invalidate)
    await dispatcher.start()
    try:
        assert dispatcher.bridge_listening is True
        await dispatcher.notify_db_change(SyncChannel.COINS_CHANGED.value, "4242")
        await asyncio.wait_for(ready.wait(), timeout=5.0)
        assert seen == [(SyncChannel.COINS_CHANGED.value, "4242")]
        assert dispatcher.events()[-1].source == "db_listen"
    finally:
        await dispatcher.stop()


@pytest.mark.asyncio
async def test_live_postgres_events_mode_skips_listen() -> None:
    dsn = os.environ.get(
        "TIMESIO_POSTGRES_DSN",
        "postgresql+asyncpg://timesio:timesio@localhost:5432/timesio",
    )
    bridge = PostgresSyncListenBridge(dsn=dsn)
    dispatcher = SyncDispatcher(mode=SyncMode.EVENTS, listen_bridge=bridge)
    await dispatcher.start()
    try:
        assert dispatcher.bridge_listening is False
        await dispatcher.notify_db_change(SyncChannel.COINS_CHANGED.value, "1")
        assert dispatcher.events() == ()
    finally:
        await dispatcher.stop()


async def _wait_for_event_source(
    dispatcher: SyncDispatcher,
    source: str,
    *,
    timeout: float,
) -> None:
    """Poll the diagnostic event log until ``source`` appears (handlers may be deduped)."""
    deadline = asyncio.get_running_loop().time() + timeout
    while asyncio.get_running_loop().time() < deadline:
        if any(event.source == source for event in dispatcher.events()):
            return
        await asyncio.sleep(0.05)
    raise TimeoutError(f"timed out waiting for sync source={source!r}")


@pytest.mark.asyncio
async def test_live_postgres_both_mode_dedupes_events_and_notify() -> None:
    dsn = os.environ.get(
        "TIMESIO_POSTGRES_DSN",
        "postgresql+asyncpg://timesio:timesio@localhost:5432/timesio",
    )
    bridge = PostgresSyncListenBridge(dsn=dsn)
    dispatcher = SyncDispatcher(
        mode=SyncMode.BOTH,
        listen_bridge=bridge,
        dedupe_window_seconds=2.0,
    )
    calls: list[str] = []

    async def on_invalidate(channel: str, payload: str) -> None:
        calls.append(f"{channel}:{payload}")

    dispatcher.subscribe(on_invalidate)
    await dispatcher.start()
    try:
        await dispatcher.publish_invalidate(SyncChannel.PLAYER_INVALIDATE.value, "55")
        await dispatcher.notify_db_change(SyncChannel.PLAYER_INVALIDATE.value, "55")
        # BOTH dedupe skips the complementary handler call; wait on the event log.
        await _wait_for_event_source(dispatcher, "db_listen", timeout=5.0)
        assert calls == [f"{SyncChannel.PLAYER_INVALIDATE.value}:55"]
        assert [e.source for e in dispatcher.events()] == ["events", "db_listen"]
    finally:
        await dispatcher.stop()
