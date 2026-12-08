"""Pydantic request/response models for the Admin HTTP API boundary."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field

from timesio.enums import (
    CoinLedgerReason,
    ModerationAction,
    ModerationToolStatus,
    ModeratorLevel,
    SyncChannel,
)


class HealthResponse(BaseModel):
    model_config = ConfigDict(frozen=True)

    status: str = "ok"
    world_id: str


class PenguinAdminView(BaseModel):
    """Admin boundary DTO — joins identity + profile + balance (not a wide row)."""

    model_config = ConfigDict(frozen=True)

    id: int
    username: str
    nickname: str
    coins_balance: int
    moderator: ModeratorLevel
    is_member: bool


class CatalogInvalidateRequest(BaseModel):
    """Trigger live catalog invalidate via SyncChannel (not Refresh polling)."""

    model_config = ConfigDict(frozen=True)

    channel: SyncChannel = SyncChannel.CATALOG_ALL


class CatalogInvalidateResponse(BaseModel):
    model_config = ConfigDict(frozen=True)

    status: str = "ok"
    channel: SyncChannel


class CoinMutationRequest(BaseModel):
    """Credit or debit amount against :class:`~timesio.domain.economy.EconomyService`."""

    model_config = ConfigDict(frozen=True)

    amount: int = Field(gt=0)
    reason: CoinLedgerReason = CoinLedgerReason.ADMIN_ADJUST


class CoinMutationResponse(BaseModel):
    model_config = ConfigDict(frozen=True)

    penguin_id: int
    delta: int
    balance_after: int
    reason: CoinLedgerReason


class KickRequest(BaseModel):
    """Optional body for admin kick (reason is audit-only for now)."""

    model_config = ConfigDict(frozen=True)

    reason: str = ""


class KickResponse(BaseModel):
    model_config = ConfigDict(frozen=True)

    status: ModerationToolStatus
    action: ModerationAction = ModerationAction.KICK
    target_id: int
    actor_id: int | None = None


__all__ = [
    "CatalogInvalidateRequest",
    "CatalogInvalidateResponse",
    "CoinMutationRequest",
    "CoinMutationResponse",
    "HealthResponse",
    "KickRequest",
    "KickResponse",
    "PenguinAdminView",
]
