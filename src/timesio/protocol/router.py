"""Phase-aware packet router registry (stubs; domain handlers register later)."""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from enum import StrEnum
from typing import Any

from timesio.protocol.codec import DecodedPacket


class ConnectionPhase(StrEnum):
    POLICY = "policy"
    LOGIN = "login"
    WORLD_PRE_JS = "world_pre_js"
    WORLD = "world"


Handler = Callable[[Any, DecodedPacket], Awaitable[None]]


@dataclass
class PacketRouter:
    """Maps ``(phase, action)`` → async handler. Capability filters come later."""

    _handlers: dict[tuple[ConnectionPhase, str], Handler] = field(default_factory=dict)

    def register(self, phase: ConnectionPhase, action: str, handler: Handler) -> None:
        self._handlers[(phase, action)] = handler

    def get(self, phase: ConnectionPhase, action: str) -> Handler | None:
        return self._handlers.get((phase, action))

    async def dispatch(self, phase: ConnectionPhase, session: Any, packet: DecodedPacket) -> bool:
        action = packet.action
        if action is None:
            return False
        handler = self.get(phase, action)
        if handler is None:
            return False
        await handler(session, packet)
        return True
