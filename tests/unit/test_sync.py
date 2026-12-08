"""SyncDispatcher OOP lifecycle and mode fan-out."""

from __future__ import annotations

import pytest

from timesio.enums import SyncMode
from timesio.sync import SyncDispatcher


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
