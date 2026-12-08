"""Out-of-band admin HTTP API (FastAPI)."""

from timesio.admin.app import create_admin_app
from timesio.admin.auth import (
    AdminAuth,
    AdminAuthError,
    AdminAuthMode,
    AdminPrincipal,
    StaffAdminAuth,
    StubAdminAuth,
)
from timesio.admin.dto import (
    CatalogInvalidateRequest,
    CatalogInvalidateResponse,
    CoinMutationRequest,
    CoinMutationResponse,
    FriendJumpTargetResponse,
    FriendListResponse,
    FriendPresenceView,
    HealthResponse,
    KickRequest,
    KickResponse,
    PenguinAdminView,
)

__all__ = [
    "AdminAuth",
    "AdminAuthError",
    "AdminAuthMode",
    "AdminPrincipal",
    "CatalogInvalidateRequest",
    "CatalogInvalidateResponse",
    "CoinMutationRequest",
    "CoinMutationResponse",
    "FriendJumpTargetResponse",
    "FriendListResponse",
    "FriendPresenceView",
    "HealthResponse",
    "KickRequest",
    "KickResponse",
    "PenguinAdminView",
    "StaffAdminAuth",
    "StubAdminAuth",
    "create_admin_app",
]
