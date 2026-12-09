"""Live sync dispatcher (``SYNC_MODE``: events | db_listen | both)."""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field

from timesio.enums import SyncMode

InvalidateHandler = Callable[[str, str], Awaitable[None]]


@dataclass
class SyncEvent:
    """One invalidate / change notification crossing the sync boundary."""

    channel: str
    payload: str
    source: str


@dataclass
class SyncDispatcher:
    """OOP sync façade over configurable modes.

    Full LISTEN/NOTIFY stays deferred here. The Kafka/NATS-shaped
    :class:`~timesio.domain.event_bus.EventBusPort` stubs live under
    ``domain.event_bus``; this type still owns SYNC_MODE policy, lifecycle,
    subscriber fan-out, and an in-process event log so services can depend on
    a real object (not a no-op skeleton).
    """

    mode: SyncMode = SyncMode.DB_LISTEN
    _running: bool = field(default=False, init=False, repr=False)
    _handlers: list[InvalidateHandler] = field(default_factory=list, repr=False)
    _events: list[SyncEvent] = field(default_factory=list, repr=False)

    @property
    def running(self) -> bool:
        return self._running

    @property
    def uses_events(self) -> bool:
        return self.mode in {SyncMode.EVENTS, SyncMode.BOTH}

    @property
    def uses_db_listen(self) -> bool:
        return self.mode in {SyncMode.DB_LISTEN, SyncMode.BOTH}

    def subscribe(self, handler: InvalidateHandler) -> None:
        """Register an async invalidate callback (admin → in-game push)."""
        self._handlers.append(handler)

    def events(self) -> tuple[SyncEvent, ...]:
        """Snapshot of published sync events (tests / diagnostics)."""
        return tuple(self._events)

    async def start(self) -> None:
        """Mark the dispatcher running for the configured mode(s)."""
        if self._running:
            return
        self._running = True

    async def stop(self) -> None:
        """Stop fan-out; leaves the event log intact for inspection."""
        self._running = False

    async def publish_invalidate(self, channel: str, payload: str = "") -> None:
        """Push an events-mode invalidate when ``uses_events``; no-op otherwise."""
        if not self._running or not self.uses_events:
            return
        await self._fanout(channel, payload, source="events")

    async def notify_db_change(self, channel: str, payload: str = "") -> None:
        """Simulate / bridge a db_listen NOTIFY when ``uses_db_listen``."""
        if not self._running or not self.uses_db_listen:
            return
        await self._fanout(channel, payload, source="db_listen")

    async def _fanout(self, channel: str, payload: str, *, source: str) -> None:
        event = SyncEvent(channel=channel, payload=payload, source=source)
        self._events.append(event)
        for handler in list(self._handlers):
            await handler(channel, payload)


__all__ = ["SyncDispatcher", "SyncEvent"]
