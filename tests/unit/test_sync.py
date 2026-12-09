"""SyncDispatcher OOP lifecycle, mode matrix, and listen-bridge fan-out."""

from __future__ import annotations

import pytest

from timesio.enums import SyncChannel, SyncMode
from timesio.sync import MemorySyncListenBridge, SyncDispatcher


@pytest.mark.asyncio
async def test_db_listen_mode_notifies_subscribers() -> None:
    dispatcher = SyncDispatcher(mode=SyncMode.DB_LISTEN)
    seen: list[tuple[str, str]] = []

    async def on_invalidate(channel: str, payload: str) -> None:
        seen.append((channel, payload))

    dispatcher.subscribe(on_invalidate)
    await dispatcher.start()
    assert dispatcher.running is True
    assert dispatcher.uses_db_listen is True
    assert dispatcher.uses_events is False

    await dispatcher.notify_db_change("penguins", "42")
    await dispatcher.publish_invalidate("penguins", "ignored")  # events off
    assert seen == [("penguins", "42")]
    assert dispatcher.events()[0].source == "db_listen"

    await dispatcher.stop()
    assert dispatcher.running is False
    await dispatcher.notify_db_change("penguins", "99")
    assert seen == [("penguins", "42")]


@pytest.mark.asyncio
async def test_events_and_both_modes() -> None:
    events_only = SyncDispatcher(mode=SyncMode.EVENTS)
    await events_only.start()
    await events_only.publish_invalidate("rooms", "100")
    await events_only.notify_db_change("rooms", "skip")
    assert [e.source for e in events_only.events()] == ["events"]

    both = SyncDispatcher(mode=SyncMode.BOTH)
    await both.start()
    await both.publish_invalidate("items", "1")
    await both.notify_db_change("items", "2")
    assert [e.source for e in both.events()] == ["events", "db_listen"]


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("mode", "expect_events", "expect_db"),
    [
        (SyncMode.EVENTS, True, False),
        (SyncMode.DB_LISTEN, False, True),
        (SyncMode.BOTH, True, True),
    ],
)
async def test_mode_matrix_publish_paths(
    mode: SyncMode,
    expect_events: bool,
    expect_db: bool,
) -> None:
    bridge = MemorySyncListenBridge()
    dispatcher = SyncDispatcher(mode=mode, listen_bridge=bridge)
    seen: list[tuple[str, str, str]] = []

    async def on_invalidate(channel: str, payload: str) -> None:
        source = dispatcher.events()[-1].source
        seen.append((source, channel, payload))

    dispatcher.subscribe(on_invalidate)
    await dispatcher.start()
    assert dispatcher.uses_events is expect_events
    assert dispatcher.uses_db_listen is expect_db
    assert dispatcher.bridge_listening is expect_db

    await dispatcher.publish_invalidate(SyncChannel.CATALOG_ITEMS.value, "9")
    await dispatcher.notify_db_change(SyncChannel.COINS_CHANGED.value, "9")

    sources = [row[0] for row in seen]
    if expect_events and expect_db:
        assert sources == ["events", "db_listen"]
    elif expect_events:
        assert sources == ["events"]
        assert bridge.notified == []
    else:
        assert sources == ["db_listen"]
        assert bridge.notified == [(SyncChannel.COINS_CHANGED.value, "9")]


@pytest.mark.asyncio
async def test_memory_bridge_delivers_before_local_simulation() -> None:
    bridge = MemorySyncListenBridge()
    dispatcher = SyncDispatcher(mode=SyncMode.DB_LISTEN, listen_bridge=bridge)
    seen: list[str] = []

    async def on_invalidate(channel: str, payload: str) -> None:
        seen.append(f"{channel}:{payload}")

    dispatcher.subscribe(on_invalidate)
    await dispatcher.start()
    await dispatcher.notify_db_change(SyncChannel.CATALOG_PLACES.value, "")
    assert seen == [f"{SyncChannel.CATALOG_PLACES.value}:"]
    assert dispatcher.events()[0].source == "db_listen"
    await dispatcher.stop()
    assert bridge.listening is False


@pytest.mark.asyncio
async def test_both_mode_dedupes_identical_handler_fanout() -> None:
    bridge = MemorySyncListenBridge()
    dispatcher = SyncDispatcher(
        mode=SyncMode.BOTH,
        listen_bridge=bridge,
        dedupe_window_seconds=1.0,
    )
    calls: list[str] = []

    async def on_invalidate(channel: str, payload: str) -> None:
        calls.append(f"{channel}:{payload}")

    dispatcher.subscribe(on_invalidate)
    await dispatcher.start()
    await dispatcher.publish_invalidate(SyncChannel.COINS_CHANGED.value, "7")
    await dispatcher.notify_db_change(SyncChannel.COINS_CHANGED.value, "7")
    assert calls == [f"{SyncChannel.COINS_CHANGED.value}:7"]
    assert [e.source for e in dispatcher.events()] == ["events", "db_listen"]


@pytest.mark.asyncio
async def test_attach_bridge_rejected_while_running() -> None:
    dispatcher = SyncDispatcher(mode=SyncMode.DB_LISTEN)
    await dispatcher.start()
    with pytest.raises(RuntimeError, match="while SyncDispatcher is running"):
        dispatcher.attach_listen_bridge(MemorySyncListenBridge())
    await dispatcher.stop()
