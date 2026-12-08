"""NUL-delimited asyncio TCP framing."""

from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator

from timesio.protocol.packets import WireEncodable

NUL = b"\x00"
FramePayload = str | bytes | WireEncodable


def _to_bytes(payload: FramePayload) -> bytes:
    if isinstance(payload, bytes):
        return payload
    if isinstance(payload, str):
        return payload.encode("utf-8")
    return payload.encode().encode("utf-8")


async def read_nul_line(reader: asyncio.StreamReader, *, limit: int = 65536) -> bytes | None:
    """Read until NUL or EOF. Returns payload without the NUL; ``None`` on EOF before data."""
    try:
        data = await reader.readuntil(NUL)
    except asyncio.IncompleteReadError as exc:
        if not exc.partial:
            return None
        return bytes(exc.partial)
    except asyncio.LimitOverrunError:
        # Drain until NUL then signal malformed by returning empty (caller disconnects).
        await reader.readuntil(NUL)
        return b""
    if len(data) > limit:
        return b""
    return data[:-1] if data.endswith(NUL) else data


async def write_nul_line(writer: asyncio.StreamWriter, payload: FramePayload) -> None:
    writer.write(_to_bytes(payload) + NUL)
    await writer.drain()


class NULFramer:
    """OOP helper wrapping a stream pair for NUL-framed CP traffic."""

    def __init__(
        self,
        reader: asyncio.StreamReader,
        writer: asyncio.StreamWriter,
        *,
        limit: int = 65536,
    ) -> None:
        self.reader = reader
        self.writer = writer
        self.limit = limit

    async def read(self) -> str | None:
        raw = await read_nul_line(self.reader, limit=self.limit)
        if raw is None:
            return None
        return raw.decode("utf-8", errors="replace")

    async def write(self, payload: FramePayload) -> None:
        await write_nul_line(self.writer, payload)

    async def lines(self) -> AsyncIterator[str]:
        while True:
            line = await self.read()
            if line is None:
                return
            yield line

    def close(self) -> None:
        self.writer.close()

    async def wait_closed(self) -> None:
        try:
            await self.writer.wait_closed()
        except ConnectionError:
            return
