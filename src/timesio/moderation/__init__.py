"""Moderation types and ban boundary DTOs (rules/LLM port stays stub until chat)."""

from __future__ import annotations

from datetime import UTC, datetime

from pydantic import BaseModel, ConfigDict, Field

from timesio.enums import BanDurationKind, BanReasonCode, ModerationAction
from timesio.errors import BanActiveError, ban_duration_kind

__all__ = [
    "BanActiveError",
    "BanDurationKind",
    "BanReasonCode",
    "BanRecord",
    "ModerationAction",
    "ban_duration_kind",
]


class BanRecord(BaseModel):
    """Boundary DTO for an active or historical ban."""

    model_config = ConfigDict(frozen=True)

    penguin_id: int
    reason: BanReasonCode = BanReasonCode.MANUAL
    starts_at: datetime
    ends_at: datetime | None = None
    issued_by_id: int | None = None
    notes: str | None = None
    revoked_at: datetime | None = Field(default=None)

    def is_active(self, *, now: datetime | None = None) -> bool:
        if self.revoked_at is not None:
            return False
        current = now if now is not None else datetime.now(UTC)
        if current.tzinfo is None:
            current = current.replace(tzinfo=UTC)
        starts = self.starts_at if self.starts_at.tzinfo else self.starts_at.replace(tzinfo=UTC)
        if starts > current:
            return False
        if self.ends_at is None:
            return True
        ends = self.ends_at if self.ends_at.tzinfo else self.ends_at.replace(tzinfo=UTC)
        return ends > current

    def duration_kind(self, *, now: datetime | None = None) -> BanDurationKind:
        current = now if now is not None else datetime.now(UTC)
        return ban_duration_kind(self.ends_at, now=current)

    def to_active_error(self, *, now: datetime | None = None) -> BanActiveError:
        current = now if now is not None else datetime.now(UTC)
        return BanActiveError(
            ends_at=self.ends_at,
            reason=self.reason,
            now=current,
            kind=self.duration_kind(now=current),
        )
