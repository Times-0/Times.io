"""Gateway session façade used by domain services for outbound packets."""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field

from timesio.domain.player import PlayerRuntime
from timesio.enums import ConnectionPhase
from timesio.gateway.connection import Connection
from timesio.protocol.packets import WireEncodable

SendFn = Callable[[str], Awaitable[None]]
Outbound = str | WireEncodable


@dataclass(slots=True)
class Session:
    """One TCP connection's domain handle."""

    session_id: str
    send: SendFn
    player: PlayerRuntime | None = None
    phase: ConnectionPhase = ConnectionPhase.WORLD_PRE_JS
    closed: bool = False
    outbound: list[str] = field(default_factory=list)
    connection: Connection | None = None
    xt_enabled: bool = False

    async def write(self, packet: Outbound) -> None:
        if self.closed:
            return
        wire = packet if isinstance(packet, str) else packet.encode()
        self.outbound.append(wire)
        if self.connection is not None:
            await self.connection.send(wire)
        else:
            await self.send(wire)

    async def close(self) -> None:
        self.closed = True
        if self.connection is not None:
            await self.connection.disconnect()

    def enable_xt(self) -> None:
        """Mark post-``j#js`` XT enable (phase advances to WORLD)."""
        self.xt_enabled = True
        self.phase = ConnectionPhase.WORLD


def memory_session(session_id: str, player: PlayerRuntime | None = None) -> Session:
    """Test helper: capture outbound packets without a socket."""

    async def _send(packet: str) -> None:
        return None

    return Session(session_id=session_id, send=_send, player=player)
