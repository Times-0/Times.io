"""Outbound connection with a bounded send queue (backpressure)."""

from __future__ import annotations

import asyncio
import contextlib
from collections.abc import Awaitable, Callable

from timesio.errors import BackpressureError, ProtocolFault
from timesio.gateway.framing import FramePayload, NULFramer
from timesio.protocol.packets import WireEncodable

SendFn = Callable[[str], Awaitable[None]]


class Connection:
    """Richer session transport than a bare ``send`` callback.

    Writer task drains a bounded queue; saturation raises ``BackpressureError``
    so the gateway can disconnect cleanly.
    """

    def __init__(
        self,
        framer: NULFramer,
        *,
        max_outbound: int = 256,
    ) -> None:
        self.framer = framer
        self.max_outbound = max_outbound
        self._queue: asyncio.Queue[str | None] = asyncio.Queue(maxsize=max_outbound)
        self._writer_task: asyncio.Task[None] | None = None
        self.closed = False
        self.fault: ProtocolFault | None = None

    async def start(self) -> None:
        if self._writer_task is None:
            self._writer_task = asyncio.create_task(self._drain(), name="conn-drain")

    async def send(self, payload: str | WireEncodable) -> None:
        if self.closed:
            return
        wire = payload if isinstance(payload, str) else payload.encode()
        try:
            self._queue.put_nowait(wire)
        except asyncio.QueueFull as exc:
            raise BackpressureError("outbound queue full") from exc

    async def write_direct(self, payload: FramePayload) -> None:
        """Bypass the queue (handshake / fatal errors before drain starts)."""
        await self.framer.write(payload)

    async def disconnect(self, fault: ProtocolFault | None = None) -> None:
        if fault is not None:
            self.fault = fault
        if self.closed:
            return
        self.closed = True
        with contextlib.suppress(asyncio.QueueFull):
            self._queue.put_nowait(None)
        if self._writer_task is not None:
            try:
                await asyncio.wait_for(self._writer_task, timeout=2.0)
            except (TimeoutError, asyncio.CancelledError):
                self._writer_task.cancel()
            self._writer_task = None
        self.framer.close()
        await self.framer.wait_closed()

    async def _drain(self) -> None:
        while True:
            item = await self._queue.get()
            if item is None:
                return
            try:
                await self.framer.write(item)
            except (ConnectionError, OSError):
                self.closed = True
                return

    def as_send_fn(self) -> SendFn:
        """Adapt to ``Session.send`` callable signature."""

        async def _send(packet: str) -> None:
            await self.send(packet)

        return _send
