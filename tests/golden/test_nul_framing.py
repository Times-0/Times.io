"""Golden / unit coverage for asyncio NUL framing."""

from __future__ import annotations

import asyncio

import pytest

from timesio.gateway.framing import NULFramer, read_nul_line, write_nul_line


@pytest.mark.asyncio
async def test_nul_roundtrip() -> None:
    server_reader: asyncio.StreamReader
    client_writer: asyncio.StreamWriter
    ready = asyncio.Event()
    received: list[str] = []

    async def _on_client(
        reader: asyncio.StreamReader, writer: asyncio.StreamWriter
    ) -> None:
        nonlocal server_reader
        server_reader = reader
        framer = NULFramer(reader, writer)
        line = await framer.read()
        assert line is not None
        received.append(line)
        await framer.write("pong")
        writer.close()
        await writer.wait_closed()
        ready.set()

    server = await asyncio.start_server(_on_client, host="127.0.0.1", port=0)
    assert server.sockets
    port = server.sockets[0].getsockname()[1]

    client_reader, client_writer = await asyncio.open_connection("127.0.0.1", port)
    await write_nul_line(client_writer, "ping")
    reply = await read_nul_line(client_reader)
    assert reply == b"pong"
    client_writer.close()
    await client_writer.wait_closed()
    await asyncio.wait_for(ready.wait(), timeout=2)
    server.close()
    await server.wait_closed()
    assert received == ["ping"]


@pytest.mark.asyncio
async def test_read_nul_eof_returns_none() -> None:
    reader = asyncio.StreamReader()
    reader.feed_eof()
    assert await read_nul_line(reader) is None
