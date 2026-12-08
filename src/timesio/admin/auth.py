"""Typed Admin API authentication (Argon2id + staff, or clear stub)."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import StrEnum
from typing import Protocol

from pydantic import BaseModel, ConfigDict

from timesio.auth.passwords import PasswordHasher
from timesio.auth.repository import AuthRepository
from timesio.domain.moderation_tools import is_staff
from timesio.enums import ModeratorLevel


class AdminAuthMode(StrEnum):
    """Which AdminAuth backend ``create_admin_app`` builds by default."""

    STUB = "stub"
    STAFF = "staff"


class AdminPrincipal(BaseModel):
    """Authenticated admin caller (HTTP Basic → staff gate)."""

    model_config = ConfigDict(frozen=True)

    username: str
    penguin_id: int | None = None
    moderator: ModeratorLevel = ModeratorLevel.NONE


class AdminAuthError(Exception):
    """Credential or staff-role failure at the admin HTTP boundary."""

    def __init__(self, detail: str = "invalid admin credentials") -> None:
        self.detail = detail
        super().__init__(detail)


class AdminAuth(Protocol):
    """Auth gate for admin routes — stub or Argon2id/staff SoR."""

    async def authenticate(self, username: str, password: str) -> AdminPrincipal: ...


@dataclass(frozen=True, slots=True)
class StubAdminAuth:
    """Clear local/test stub with fixed credentials (always staff).

    Prefer :class:`StaffAdminAuth` once AuthRepository is wired to Postgres.
    """

    username: str = "admin"
    password: str = "admin"
    penguin_id: int | None = None
    moderator: ModeratorLevel = ModeratorLevel.MODERATOR

    async def authenticate(self, username: str, password: str) -> AdminPrincipal:
        if username != self.username or password != self.password:
            raise AdminAuthError("invalid admin credentials")
        return AdminPrincipal(
            username=self.username,
            penguin_id=self.penguin_id,
            moderator=self.moderator,
        )


@dataclass
class StaffAdminAuth:
    """Verify Argon2id password against SoR and require ``is_staff`` moderator."""

    repo: AuthRepository
    passwords: PasswordHasher = field(default_factory=PasswordHasher)

    async def authenticate(self, username: str, password: str) -> AdminPrincipal:
        row = await self.repo.get_by_username(username)
        if row is None or not self.passwords.verify(password, row.password_hash):
            raise AdminAuthError("invalid admin credentials")
        profile = await self.repo.get_profile(row.penguin_id)
        if profile is None or not is_staff(profile.moderator):
            raise AdminAuthError("admin staff role required")
        return AdminPrincipal(
            username=row.username,
            penguin_id=row.penguin_id,
            moderator=profile.moderator,
        )


__all__ = [
    "AdminAuth",
    "AdminAuthError",
    "AdminAuthMode",
    "AdminPrincipal",
    "StaffAdminAuth",
    "StubAdminAuth",
]
