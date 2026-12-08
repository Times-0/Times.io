"""OOP XT outbound packet types — encode via ``.encode()``, never domain f-strings."""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Protocol, runtime_checkable

from pydantic import BaseModel, ConfigDict, Field, field_validator

from timesio.errors import WireError
from timesio.protocol.codec import encode_xt_parts


@runtime_checkable
class WireEncodable(Protocol):
    """Anything the gateway/session can send as a NUL-framed UTF-8 line."""

    def encode(self) -> str: ...


class XtPacket(BaseModel, ABC):
    """Frozen outbound XT message. Subclasses declare wire parts; encoding is shared."""

    model_config = ConfigDict(frozen=True)

    @abstractmethod
    def parts(self) -> tuple[object, ...]:
        """Ordered XT tokens after the ``%xt%`` prefix (no trailing empty)."""

    def encode(self) -> str:
        return encode_xt_parts(*self.parts())


# --- Single-opcode room / presence replies ---


class JoinRoomPacket(XtPacket):
    """Join-room reply: ``%xt%jr%<internal>%<ext>%<occupants>%``."""

    room_id: int
    ext_id: int
    occupants: str = ""

    def parts(self) -> tuple[object, ...]:
        return ("jr", self.room_id, self.ext_id, self.occupants)


class AddPlayerPacket(XtPacket):
    """Add-player: ``%xt%ap%<internal>%<player_string>%``."""

    room_id: int
    player_string: str

    def parts(self) -> tuple[object, ...]:
        return ("ap", self.room_id, self.player_string)


class RemovePlayerPacket(XtPacket):
    """Remove-player: ``%xt%rp%<internal>%<penguin_id>%``."""

    room_id: int
    penguin_id: int

    def parts(self) -> tuple[object, ...]:
        return ("rp", self.room_id, self.penguin_id)


class ErrorPacket(XtPacket):
    """Wire error: ``%xt%e%<room>%<code>%``."""

    code: int
    room_id: int = -1

    @field_validator("code", mode="before")
    @classmethod
    def _coerce_wire_error(cls, value: WireError | int) -> int:
        if isinstance(value, WireError):
            return int(value)
        return int(value)

    def parts(self) -> tuple[object, ...]:
        return ("e", self.room_id, self.code)


class HeartbeatPacket(XtPacket):
    """Heartbeat ack: ``%xt%h%<room>%``."""

    room_id: int = -1

    def parts(self) -> tuple[object, ...]:
        return ("h", self.room_id)


# --- Join-server spine stubs ---


class JoinServerPacket(XtPacket):
    """Join-server ack stub: ``%xt%js%-1%<penguin_id>%0%1%``."""

    penguin_id: int
    room_id: int = -1
    agent: int = 0
    moderator: int = 1

    def parts(self) -> tuple[object, ...]:
        return ("js", self.room_id, self.penguin_id, self.agent, self.moderator)


class GetPlayerStampsPacket(XtPacket):
    """Get-player-stamps stub: ``%xt%gps%-1%``."""

    room_id: int = -1

    def parts(self) -> tuple[object, ...]:
        return ("gps", self.room_id)


class LoadPlayerPacket(XtPacket):
    """Load-player stub: ``%xt%lp%-1%<player>%<id>%0%0%0%0%0%0%``."""

    player_string: str
    penguin_id: int
    room_id: int = -1
    zeros: tuple[int, ...] = Field(default=(0, 0, 0, 0, 0, 0))

    def parts(self) -> tuple[object, ...]:
        return ("lp", self.room_id, self.player_string, self.penguin_id, *self.zeros)


# --- Dual-form helper for category#handler opcodes ---


class DualXtPacket(XtPacket):
    """Generic ``%xt%<category>%<handler>%<room>%...%`` builder for outbound dual XT."""

    category: str
    handler: str
    room_id: int
    args: tuple[object, ...] = ()

    def parts(self) -> tuple[object, ...]:
        return (self.category, self.handler, self.room_id, *self.args)
