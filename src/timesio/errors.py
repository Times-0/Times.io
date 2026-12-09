"""Centralized wire codes, protocol faults, and typed domain exceptions."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from enum import IntEnum, StrEnum
from typing import TYPE_CHECKING

from timesio.enums import AuthFailureKind, BanDurationKind, BanReasonCode, MatchFailureKind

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
    ALREADY_OWNED = 400
    INSUFFICIENT_FUNDS = 401
    ITEM_NOT_FOUND = 402
    MAX_QUANTITY = 403
    INSUFFICIENT_MEDALS = 405
    MAX_IGLOO_PUFFLES = 443
    BAN_HOURS = 601
    BAN_MINUTES = 602
    BOOK_ANSWER_WRONG = 712
    BOOK_ATTEMPTS_EXCEEDED = 713
    REDEEM_CODE_INVALID = 720
    REDEEM_CODE_USED = 721
    REDEEM_CODE_EXPIRED = 726
    MEMBER_ONLY = 999

    def packet(self, room_id: int = -1) -> str:
        """XT error packet ``%xt%e%<room>%<code>%`` via ``ErrorPacket``."""
        return self.as_packet(room_id=room_id).encode()

    def as_packet(self, room_id: int = -1) -> ErrorPacket:
        from timesio.protocol.packets import ErrorPacket as _ErrorPacket

        return _ErrorPacket(code=self, room_id=room_id)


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


class InsufficientFundsError(DomainError):
    """Purchase / spend rejected for insufficient coins."""

    def __init__(self, *, balance: int = 0, required: int = 0) -> None:
        self.wire = WireError.INSUFFICIENT_FUNDS
        self.balance = balance
        self.required = required
        super().__init__(
            f"insufficient funds: balance={balance} required={required}",
        )


class BanActiveError(DomainError):
    """Login / world attach blocked because a ban is currently active."""

    def __init__(
        self,
        *,
        ends_at: datetime | None,
        reason: BanReasonCode = BanReasonCode.MANUAL,
        now: datetime | None = None,
        kind: BanDurationKind | None = None,
    ) -> None:
        self.ends_at = ends_at
        self.reason = reason
        self.now = now if now is not None else datetime.now(UTC)
        self.kind = kind if kind is not None else ban_duration_kind(ends_at, now=self.now)
        self.wire = wire_error_for_ban_duration(self.kind)
        super().__init__(f"ban active until {ends_at!s} ({self.kind.value})")


class AuthError(DomainError):
    """Credential / confirm / arena failure that maps to ``WireError.LOGIN_FAIL``."""

    def __init__(self, kind: AuthFailureKind) -> None:
        self.kind = kind
        self.wire = WireError.LOGIN_FAIL
        super().__init__(kind.value)


class MatchError(DomainError):
    """Match / waddle lifecycle failure with optional wire mapping."""

    def __init__(
        self,
        kind: MatchFailureKind,
        *,
        wire: WireError | None = None,
    ) -> None:
        self.kind = kind
        self.wire = wire
        super().__init__(kind.value)


class ProtocolError(TimesioError):
    """Inbound wire failed validation; gateway should disconnect."""

    def __init__(self, fault: ProtocolFault, detail: str = "") -> None:
        self.fault = fault
        self.detail = detail
        super().__init__(f"{fault}: {detail}" if detail else str(fault))


class BackpressureError(TimesioError):
    """Outbound send queue saturated; connection should close."""


def ban_duration_kind(ends_at: datetime | None, *, now: datetime | None = None) -> BanDurationKind:
    """Map remaining ban time to wire presentation (hours vs minutes).

    Indefinite bans (``ends_at is None``) use hours UX.
    Remaining ≥ 1 hour → ``BAN_HOURS`` (601); otherwise ``BAN_MINUTES`` (602).
    """
    if ends_at is None:
        return BanDurationKind.HOURS
    current = now if now is not None else datetime.now(UTC)
    if ends_at.tzinfo is None:
        ends_at = ends_at.replace(tzinfo=UTC)
    if current.tzinfo is None:
        current = current.replace(tzinfo=UTC)
    remaining = ends_at - current
    if remaining >= timedelta(hours=1):
        return BanDurationKind.HOURS
    return BanDurationKind.MINUTES


def wire_error_for_ban_duration(kind: BanDurationKind) -> WireError:
    """``BanDurationKind`` → ``WireError.BAN_HOURS`` / ``BAN_MINUTES``."""
    if kind is BanDurationKind.HOURS:
        return WireError.BAN_HOURS
    return WireError.BAN_MINUTES


def encode_xt_error(code: WireError | int, room_id: int = -1) -> str:
    """Build an XT error packet without trailing NUL."""
    from timesio.protocol.packets import ErrorPacket

    return ErrorPacket(code=code, room_id=room_id).encode()


# Back-compat name used by protocol exports / golden tests.
encode_error = encode_xt_error
