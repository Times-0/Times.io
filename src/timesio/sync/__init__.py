"""Live sync dispatcher (``SYNC_MODE``: events | db_listen | both)."""

from __future__ import annotations

import time
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field

from timesio.enums import SyncMode
from timesio.sync.pg_listen import (
    PG_ENVELOPE_CHANNEL,
    MemorySyncListenBridge,
    PostgresSyncListenBridge,
    SyncListenBridge,
    decode_notify_payload,
    encode_notify_payload,
    pg_channel_for_sync,
    sqlalchemy_dsn_to_asyncpg,
    sync_channel_from_pg,
)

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

    * ``events`` — in-process (and later Redis) domain invalidate fan-out.
    * ``db_listen`` — Postgres LISTEN/NOTIFY via an attached
      :class:`~timesio.sync.pg_listen.SyncListenBridge` (default when a DSN is
      wired at world boot). Without a bridge, ``notify_db_change`` stays an
      in-process simulation so unit tests need no Postgres.
    * ``both`` — events + db_listen; handler fan-out dedupes identical
      ``(channel, payload)`` pairs inside ``dedupe_window_seconds``.

    Kafka/NATS-shaped buses stay under ``domain.event_bus``; this type owns
    SYNC_MODE policy, lifecycle, and subscriber fan-out.
    """

    mode: SyncMode = SyncMode.DB_LISTEN
    listen_bridge: SyncListenBridge | None = None
    dedupe_window_seconds: float = 0.5
    _running: bool = field(default=False, init=False, repr=False)
    _handlers: list[InvalidateHandler] = field(default_factory=list, repr=False)
    _events: list[SyncEvent] = field(default_factory=list, repr=False)
    _recent: dict[tuple[str, str], tuple[float, str]] = field(default_factory=dict, repr=False)

    @property
    def running(self) -> bool:
        return self._running

    @property
    def uses_events(self) -> bool:
        return self.mode in {SyncMode.EVENTS, SyncMode.BOTH}

    @property
    def uses_db_listen(self) -> bool:
        return self.mode in {SyncMode.DB_LISTEN, SyncMode.BOTH}

    @property
    def bridge_listening(self) -> bool:
        bridge = self.listen_bridge
        return bridge is not None and bridge.listening

    def subscribe(self, handler: InvalidateHandler) -> None:
        """Register an async invalidate callback (admin → in-game push)."""
        self._handlers.append(handler)

    def events(self) -> tuple[SyncEvent, ...]:
        """Snapshot of published sync events (tests / diagnostics)."""
        return tuple(self._events)

    def attach_listen_bridge(self, bridge: SyncListenBridge) -> None:
        """Attach a LISTEN/NOTIFY transport (no-op when mode is events-only)."""
        if self._running:
            raise RuntimeError("cannot attach listen bridge while SyncDispatcher is running")
        self.listen_bridge = bridge

    def attach_postgres_dsn(self, dsn: str) -> PostgresSyncListenBridge:
        """Build and attach a :class:`PostgresSyncListenBridge` from a SQLAlchemy DSN."""
        bridge = PostgresSyncListenBridge(dsn=dsn)
        self.attach_listen_bridge(bridge)
        return bridge

    async def start(self) -> None:
        """Mark the dispatcher running; start LISTEN when db_listen + bridge."""
        if self._running:
            return
        self._running = True
        if self.uses_db_listen and self.listen_bridge is not None:
            await self.listen_bridge.start(self._on_bridge_notify)

    async def stop(self) -> None:
        """Stop fan-out and LISTEN; leaves the event log intact for inspection."""
        self._running = False
        if self.listen_bridge is not None:
            await self.listen_bridge.stop()

    async def publish_invalidate(self, channel: str, payload: str = "") -> None:
        """Push an events-mode invalidate when ``uses_events``; no-op otherwise."""
        if not self._running or not self.uses_events:
            return
        await self._fanout(channel, payload, source="events")

    async def notify_db_change(self, channel: str, payload: str = "") -> None:
        """Publish a db_listen invalidate.

        When a listen bridge is attached, this issues NOTIFY (or the memory
        bridge equivalent) and relies on the bridge callback for local fan-out.
        Without a bridge, fan-out is in-process so tests can simulate NOTIFY.
        """
        if not self._running or not self.uses_db_listen:
            return
        if self.listen_bridge is not None:
            await self.listen_bridge.notify(channel, payload)
            return
        await self._fanout(channel, payload, source="db_listen")

    async def _on_bridge_notify(self, channel: str, payload: str) -> None:
        if not self._running or not self.uses_db_listen:
            return
        await self._fanout(channel, payload, source="db_listen")

    async def _fanout(self, channel: str, payload: str, *, source: str) -> None:
        event = SyncEvent(channel=channel, payload=payload, source=source)
        self._events.append(event)
        if self._should_skip_handlers(channel, payload, source=source):
            return
        for handler in list(self._handlers):
            await handler(channel, payload)

    def _should_skip_handlers(self, channel: str, payload: str, *, source: str) -> bool:
        """Skip the complementary ``both`` path (events ↔ db_listen) only.

        A later invalidate from the *same* source (e.g. a second NOTIFY) must
        still fan out — empty catalog payloads would otherwise collapse.
        """
        if self.mode is not SyncMode.BOTH or self.dedupe_window_seconds <= 0:
            return False
        key = (channel, payload)
        now = time.monotonic()
        cutoff = now - self.dedupe_window_seconds
        stale = [k for k, (ts, _) in self._recent.items() if ts < cutoff]
        for old in stale:
            del self._recent[old]
        previous = self._recent.get(key)
        self._recent[key] = (now, source)
        if previous is None:
            return False
        prev_ts, prev_source = previous
        if prev_ts < cutoff:
            return False
        return prev_source != source

__all__ = [
    "PG_ENVELOPE_CHANNEL",
    "MemorySyncListenBridge",
    "PostgresSyncListenBridge",
    "SyncDispatcher",
    "SyncEvent",
    "SyncListenBridge",
    "decode_notify_payload",
    "encode_notify_payload",
    "pg_channel_for_sync",
    "sqlalchemy_dsn_to_asyncpg",
    "sync_channel_from_pg",
]
