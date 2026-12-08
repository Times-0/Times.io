"""Centralized wire codes, protocol faults, and typed domain exceptions."""

from __future__ import annotations

from enum import IntEnum, StrEnum
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from timesio.protocol.packets import ErrorPacket


class WireError(IntEnum):
    """CP wire ``e`` codes preserved from the behavior inventory."""

    ALREADY_ONLINE = 3
    LOGIN_FAIL = 101
    BUSY = 200
    FULL = 210
    WORLD_FULL = 211
    MISSING_ITEM = 212
    WRONG_TYPE = 213
    INSUFFICIENT_FUNDS = 401
    BAN_HOURS = 601
    BAN_MINUTES = 602
    MEMBER_ONLY = 999

    def packet(self, room_id: int = -1) -> str:
        """XT error packet ``%xt%e%<room>%<code>%`` via ``ErrorPacket``."""
        return self.as_packet(room_id=room_id).encode()

    def as_packet(self, room_id: int = -1) -> ErrorPacket:
        from timesio.protocol.packets import ErrorPacket as _ErrorPacket

        return _ErrorPacket(code=int(self), room_id=room_id)


# Domain alias used by room join gates (same IntEnum members).
RoomError = WireError


class ProtocolFault(StrEnum):
    """TE00x-class disconnect reasons for malformed / invalid inbound wire."""

    MALFORMED_XT = "TE001"
    MALFORMED_XML = "TE002"
    OVERSIZE = "TE003"
    UNKNOWN = "TE004"


class TimesioError(Exception):
    """Base for typed Times.io domain / protocol exceptions."""


class DomainError(TimesioError):
    """Business-rule failure distinct from raw wire codes."""


class FeatureNotAvailable(DomainError):
    """Handler requires a client capability the session does not have."""

    def __init__(self, action: str, required: str) -> None:
        self.action = action
        self.required = required
        super().__init__(f"{action} requires capability {required}")


class CapacityError(DomainError):
    """World or room at capacity."""

    def __init__(self, *, wire: WireError = WireError.FULL) -> None:
        self.wire = wire
        super().__init__(wire.name)


class ProtocolError(TimesioError):
    """Inbound wire failed validation; gateway should disconnect."""

    def __init__(self, fault: ProtocolFault, detail: str = "") -> None:
        self.fault = fault
        self.detail = detail
        super().__init__(f"{fault}: {detail}" if detail else str(fault))


class BackpressureError(TimesioError):
    """Outbound send queue saturated; connection should close."""


def encode_xt_error(code: int, room_id: int = -1) -> str:
    """Build an XT error packet without trailing NUL."""
    from timesio.protocol.packets import ErrorPacket

    return ErrorPacket(code=code, room_id=room_id).encode()


# Back-compat name used by protocol exports / golden tests.
encode_error = encode_xt_error
