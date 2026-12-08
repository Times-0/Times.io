"""Enums / errors / ban clarity-bar invariants."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest

from timesio.enums import (
    BanDurationKind,
    BanReasonCode,
    CoinLedgerReason,
    ModerationAction,
)
from timesio.errors import (
    BanActiveError,
    InsufficientFundsError,
    WireError,
    ban_duration_kind,
    encode_xt_error,
    wire_error_for_ban_duration,
)
from timesio.moderation import BanRecord
from timesio.protocol.packets import ErrorPacket


def test_wire_error_codes_unique_and_include_bans() -> None:
    values = [int(member) for member in WireError]
    assert len(values) == len(set(values))
    assert WireError.BAN_HOURS == 601
    assert WireError.BAN_MINUTES == 602
    assert WireError.ALREADY_OWNED == 400
    assert WireError.INSUFFICIENT_FUNDS == 401
    assert WireError.ITEM_NOT_FOUND == 402
    assert WireError.MAX_QUANTITY == 403
    assert WireError.REDEEM_CODE_INVALID == 720
    assert WireError.REDEEM_CODE_USED == 721
    assert WireError.REDEEM_CODE_EXPIRED == 726


def test_error_packet_accepts_wire_error_enum() -> None:
    packet = ErrorPacket(code=WireError.LOGIN_FAIL)
    assert packet.code == 101
    assert packet.encode() == "%xt%e%-1%101%"
    assert encode_xt_error(WireError.FULL, room_id=100) == "%xt%e%100%210%"


@pytest.mark.parametrize(
    ("remaining", "expected"),
    [
        (timedelta(hours=2), BanDurationKind.HOURS),
        (timedelta(hours=1), BanDurationKind.HOURS),
        (timedelta(minutes=59), BanDurationKind.MINUTES),
        (timedelta(seconds=30), BanDurationKind.MINUTES),
    ],
)
def test_ban_duration_kind_threshold(
    remaining: timedelta,
    expected: BanDurationKind,
) -> None:
    now = datetime(2026, 12, 8, 12, 0, tzinfo=UTC)
    ends = now + remaining
    assert ban_duration_kind(ends, now=now) is expected
    assert wire_error_for_ban_duration(expected) in {
        WireError.BAN_HOURS,
        WireError.BAN_MINUTES,
    }


def test_indefinite_ban_uses_hours_wire() -> None:
    assert ban_duration_kind(None) is BanDurationKind.HOURS
    err = BanActiveError(ends_at=None, reason=BanReasonCode.EXPLOIT)
    assert err.wire is WireError.BAN_HOURS
    assert err.reason is BanReasonCode.EXPLOIT


def test_ban_active_error_minutes_wire() -> None:
    now = datetime(2026, 12, 8, 12, 0, tzinfo=UTC)
    ends = now + timedelta(minutes=20)
    err = BanActiveError(ends_at=ends, now=now, reason=BanReasonCode.TOXICITY)
    assert err.kind is BanDurationKind.MINUTES
    assert err.wire is WireError.BAN_MINUTES
    assert err.wire.as_packet().encode() == "%xt%e%-1%602%"


def test_ban_record_to_active_error() -> None:
    now = datetime(2026, 12, 8, 12, 0, tzinfo=UTC)
    record = BanRecord(
        penguin_id=7,
        reason=BanReasonCode.MANUAL,
        starts_at=now - timedelta(hours=1),
        ends_at=now + timedelta(hours=5),
    )
    assert record.is_active(now=now)
    assert record.duration_kind(now=now) is BanDurationKind.HOURS
    err = record.to_active_error(now=now)
    assert err.wire is WireError.BAN_HOURS
    assert isinstance(err, BanActiveError)


def test_revoked_ban_not_active() -> None:
    now = datetime(2026, 12, 8, 12, 0, tzinfo=UTC)
    record = BanRecord(
        penguin_id=1,
        starts_at=now - timedelta(days=1),
        ends_at=now + timedelta(days=1),
        revoked_at=now - timedelta(hours=1),
    )
    assert not record.is_active(now=now)


def test_insufficient_funds_maps_to_wire() -> None:
    err = InsufficientFundsError(balance=10, required=50)
    assert err.wire is WireError.INSUFFICIENT_FUNDS


def test_moderation_and_ledger_enums_stable() -> None:
    assert BanReasonCode.MANUAL.value == "manual"
    assert ModerationAction.BAN.value == "ban"
    assert CoinLedgerReason.PURCHASE.value == "purchase"
    assert set(ModerationAction) >= {
        ModerationAction.WARN,
        ModerationAction.MUTE,
        ModerationAction.KICK,
        ModerationAction.BAN,
        ModerationAction.UNBAN,
    }
