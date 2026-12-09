"""Postgres LISTEN/NOTIFY bridge for ``SYNC_MODE=db_listen|both``.

Uses a dedicated non-pooled asyncpg connection for ``LISTEN`` and short-lived
connections (or the same factory) for ``NOTIFY``. Channel names are sanitized
from :class:`~timesio.enums.SyncChannel` values so dotted catalog names stay
valid Postgres identifiers.
"""

from __future__ import annotations

import asyncio
import contextlib
import json
import logging
from collections.abc import Awaitable, Callable, Iterable
from dataclasses import dataclass, field
from typing import Protocol

import asyncpg

from timesio.enums import SyncChannel

logger = logging.getLogger(__name__)

NotifyHandler = Callable[[str, str], Awaitable[None]]

# Single envelope channel keeps LISTEN set small and avoids dotted identifiers.
PG_ENVELOPE_CHANNEL = "timesio_sync"
_PAYLOAD_MAX = 7800  # leave headroom under Postgres NOTIFY 8000-byte limit


def sqlalchemy_dsn_to_asyncpg(dsn: str) -> str:
    """Convert ``postgresql+asyncpg://…`` to an asyncpg-compatible URL."""
    if dsn.startswith("postgresql+asyncpg://"):
        return "postgresql://" + dsn.removeprefix("postgresql+asyncpg://")
    if dsn.startswith("postgres+asyncpg://"):
        return "postgresql://" + dsn.removeprefix("postgres+asyncpg://")
    return dsn


def pg_channel_for_sync(channel: str) -> str:
    """Map a SyncChannel (or free-form) name onto a Postgres LISTEN channel."""
    cleaned = channel.strip().replace(".", "_").replace("-", "_")
    if not cleaned:
        return PG_ENVELOPE_CHANNEL
    if cleaned == PG_ENVELOPE_CHANNEL or cleaned.startswith("timesio_"):
        return cleaned
    return f"timesio_{cleaned}"


def sync_channel_from_pg(pg_channel: str) -> str:
    """Inverse of :func:`pg_channel_for_sync` for known SyncChannel values."""
    if pg_channel == PG_ENVELOPE_CHANNEL:
        return SyncChannel.CATALOG_ALL.value
    if pg_channel.startswith("timesio_"):
        body = pg_channel.removeprefix("timesio_")
        dotted = body.replace("_", ".")
        for member in SyncChannel:
            if member.value == body or member.value == dotted:
                return member.value
            if pg_channel_for_sync(member.value) == pg_channel:
                return member.value
        return body.replace("_", ".")
    return pg_channel


def encode_notify_payload(channel: str, payload: str = "") -> str:
    """JSON envelope for the shared ``timesio_sync`` channel."""
    body = json.dumps({"channel": channel, "payload": payload}, separators=(",", ":"))
    if len(body.encode()) > _PAYLOAD_MAX:
        raise ValueError("NOTIFY payload exceeds Postgres size budget")
    return body


def decode_notify_payload(raw: str) -> tuple[str, str]:
    """Parse envelope JSON; fall back to empty payload for legacy bare ids."""
    text = raw.strip()
    if not text:
        return ("", "")
    if text.startswith("{"):
        data = json.loads(text)
        if not isinstance(data, dict):
            raise ValueError("NOTIFY JSON envelope must be an object")
        channel = str(data.get("channel", ""))
        payload = str(data.get("payload", ""))
        return (channel, payload)
    return ("", text)


class SyncListenBridge(Protocol):
    """Port for db_listen transport (Postgres or in-process stand-in)."""

    @property
    def listening(self) -> bool: ...

    async def start(self, handler: NotifyHandler) -> None: ...

    async def stop(self) -> None: ...

    async def notify(self, channel: str, payload: str = "") -> None: ...


@dataclass
class MemorySyncListenBridge:
    """In-process LISTEN/NOTIFY stand-in for unit tests (no Postgres).

    ``notify`` delivers immediately to the started handler — same contract as a
    same-process Postgres echo, without requiring a live database.
    """

    _handler: NotifyHandler | None = field(default=None, init=False, repr=False)
    _running: bool = field(default=False, init=False, repr=False)
    notified: list[tuple[str, str]] = field(default_factory=list, repr=False)

    @property
    def listening(self) -> bool:
        return self._running

    async def start(self, handler: NotifyHandler) -> None:
        if self._running:
            return
        self._handler = handler
        self._running = True

    async def stop(self) -> None:
        self._running = False
        self._handler = None

    async def notify(self, channel: str, payload: str = "") -> None:
        self.notified.append((channel, payload))
        if not self._running or self._handler is None:
            return
        await self._handler(channel, payload)


@dataclass
class PostgresSyncListenBridge:
    """asyncpg LISTEN loop + ``pg_notify`` publish path.

    Listens on the shared :data:`PG_ENVELOPE_CHANNEL` and on per-``SyncChannel``
    sanitized names so either envelope or bare-channel NOTIFY writers work.
    """

    dsn: str
    channels: tuple[str, ...] = field(default_factory=tuple)
    reconnect_delay_seconds: float = 1.0
    _asyncpg_dsn: str = field(init=False, repr=False)
    _handler: NotifyHandler | None = field(default=None, init=False, repr=False)
    _conn: asyncpg.Connection | None = field(default=None, init=False, repr=False)
    _task: asyncio.Task[None] | None = field(default=None, init=False, repr=False)
    _queue: asyncio.Queue[tuple[str, str]] = field(init=False, repr=False)
    _running: bool = field(default=False, init=False, repr=False)
    _pg_channels: tuple[str, ...] = field(init=False, repr=False)

    def __post_init__(self) -> None:
        self._asyncpg_dsn = sqlalchemy_dsn_to_asyncpg(self.dsn)
        self._queue = asyncio.Queue()
        wanted: list[str] = [PG_ENVELOPE_CHANNEL]
        source: Iterable[str] = self.channels or (member.value for member in SyncChannel)
        for name in source:
            pg_name = pg_channel_for_sync(name)
            if pg_name not in wanted:
                wanted.append(pg_name)
        self._pg_channels = tuple(wanted)

    @property
    def listening(self) -> bool:
        return self._running and self._conn is not None and not self._conn.is_closed()

    async def start(self, handler: NotifyHandler) -> None:
        if self._running:
            return
        self._handler = handler
        self._running = True
        await self._open_listen()
        self._task = asyncio.create_task(self._dispatch_loop(), name="timesio:sync-listen")

    async def stop(self) -> None:
        self._running = False
        task = self._task
        self._task = None
        if task is not None:
            task.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await task
        await self._close_listen()
        self._handler = None

    async def notify(self, channel: str, payload: str = "") -> None:
        """Publish via ``pg_notify`` on the shared envelope channel only.

        Per-``SyncChannel`` LISTEN aliases remain for external/SQL writers that
        issue bare ``NOTIFY timesio_<channel>, '<id>'``; app publishers use the
        JSON envelope so a single delivery reaches every listener.
        """
        envelope = encode_notify_payload(channel, payload)
        conn = await asyncpg.connect(self._asyncpg_dsn)
        try:
            await conn.execute("SELECT pg_notify($1, $2)", PG_ENVELOPE_CHANNEL, envelope)
        finally:
            await conn.close()

    async def _open_listen(self) -> None:
        await self._close_listen()
        conn = await asyncpg.connect(self._asyncpg_dsn)
        for pg_channel in self._pg_channels:
            await conn.add_listener(pg_channel, self._on_notification)
        self._conn = conn

    async def _close_listen(self) -> None:
        conn = self._conn
        self._conn = None
        if conn is None or conn.is_closed():
            return
        for pg_channel in self._pg_channels:
            with contextlib.suppress(Exception):
                await conn.remove_listener(pg_channel, self._on_notification)
        await conn.close()

    def _on_notification(
        self,
        _connection: asyncpg.Connection,
        _pid: int,
        channel: str,
        payload: str,
    ) -> None:
        try:
            self._queue.put_nowait((channel, payload or ""))
        except asyncio.QueueFull:
            logger.warning("sync listen queue full; dropping NOTIFY on %s", channel)

    async def _dispatch_loop(self) -> None:
        assert self._handler is not None
        handler = self._handler
        while self._running:
            try:
                pg_channel, raw = await self._queue.get()
            except asyncio.CancelledError:
                raise
            try:
                sync_channel, payload = self._decode_delivery(pg_channel, raw)
                if not sync_channel:
                    continue
                await handler(sync_channel, payload)
            except Exception:
                logger.exception("sync listen handler failed for %s", pg_channel)
                # Reconnect on connection death; ignore handler bugs.
                if self._conn is None or self._conn.is_closed():
                    await self._reconnect()

    def _decode_delivery(self, pg_channel: str, raw: str) -> tuple[str, str]:
        if pg_channel == PG_ENVELOPE_CHANNEL:
            return decode_notify_payload(raw)
        sync_channel = sync_channel_from_pg(pg_channel)
        return (sync_channel, raw)

    async def _reconnect(self) -> None:
        if not self._running:
            return
        logger.warning("sync LISTEN connection lost; reconnecting")
        await asyncio.sleep(self.reconnect_delay_seconds)
        if not self._running:
            return
        try:
            await self._open_listen()
        except Exception:
            logger.exception("sync LISTEN reconnect failed")


__all__ = [
    "PG_ENVELOPE_CHANNEL",
    "MemorySyncListenBridge",
    "NotifyHandler",
    "PostgresSyncListenBridge",
    "SyncListenBridge",
    "decode_notify_payload",
    "encode_notify_payload",
    "pg_channel_for_sync",
    "sqlalchemy_dsn_to_asyncpg",
    "sync_channel_from_pg",
]
