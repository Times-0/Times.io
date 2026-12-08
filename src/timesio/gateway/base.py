"""Shared asyncio TCP gateway base for login + world listeners."""

from __future__ import annotations

import asyncio
from abc import ABC, abstractmethod

from timesio.errors import ProtocolError, ProtocolFault
from timesio.gateway.connection import Connection
from timesio.gateway.framing import NULFramer
from timesio.infra.config import Settings
from timesio.protocol.codec import DecodedPacket, decode_packet
from timesio.protocol.validation import validate_inbound


class Gateway(ABC):
    """Owns the listen loop; subclasses handle one accepted connection."""

    def __init__(self, settings: Settings) -> None:
        self.settings = settings

    @property
    @abstractmethod
    def host(self) -> str: ...

    @property
    @abstractmethod
    def port(self) -> int: ...

    @abstractmethod
    async def on_connection(
        self,
        reader: asyncio.StreamReader,
        writer: asyncio.StreamWriter,
    ) -> None: ...

    async def serve(self) -> None:
        server = await asyncio.start_server(self.on_connection, host=self.host, port=self.port)
        async with server:
            await server.serve_forever()

    def open_connection(
        self,
        reader: asyncio.StreamReader,
        writer: asyncio.StreamWriter,
        *,
        max_outbound: int | None = None,
    ) -> Connection:
        framer = NULFramer(reader, writer)
        size = max_outbound if max_outbound is not None else self.settings.outbound_queue_size
        return Connection(framer, max_outbound=size)

    def decode_and_validate(self, line: str) -> DecodedPacket:
        packet = decode_packet(line)
        validate_inbound(packet)
        return packet

    async def read_validated(self, connection: Connection) -> DecodedPacket | None:
        line = await connection.framer.read()
        if line is None:
            return None
        if line == "":
            raise ProtocolError(ProtocolFault.OVERSIZE, "empty after oversize drain")
        return self.decode_and_validate(line)
