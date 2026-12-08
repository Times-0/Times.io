"""Credential authentication against SoR + Argon2id."""

from __future__ import annotations

import secrets
from dataclasses import dataclass, field

from timesio.auth.dto import AuthSuccess, WorldEndpoint
from timesio.auth.passwords import PasswordHasher
from timesio.auth.repository import AuthRepository
from timesio.auth.worlds import WorldDirectory
from timesio.domain.presence import PresenceService
from timesio.enums import AuthFailureKind, Capability, ClientMode, LoginArena
from timesio.errors import AuthError
from timesio.infra.rate_limit import RateLimiter
from timesio.protocol.adapters.sniff import sniff_capability
from timesio.protocol.packets import LoginSuccessPacket


@dataclass
class AuthService:
    """Login-side auth: verify, ban-check, mint confirm, build ``l`` packet."""

    repo: AuthRepository
    presence: PresenceService
    worlds: WorldDirectory
    passwords: PasswordHasher = field(default_factory=PasswordHasher)
    client_mode: ClientMode = ClientMode.CROSS
    allowed_arenas: frozenset[LoginArena] = field(
        default_factory=lambda: frozenset({LoginArena.W1})
    )
    rate_limiter: RateLimiter | None = None

    async def authenticate(self, *, nick: str, password: str, arena: str) -> AuthSuccess:
        try:
            login_arena = LoginArena(arena)
        except ValueError as exc:
            raise AuthError(AuthFailureKind.ARENA_DENIED) from exc
        if login_arena not in self.allowed_arenas:
            raise AuthError(AuthFailureKind.ARENA_DENIED)

        username = nick.split("|", 1)[0]
        if self.rate_limiter is not None:
            subject = username.casefold()
            if not await self.rate_limiter.allow(subject):
                raise AuthError(AuthFailureKind.RATE_LIMITED)

        row = await self.repo.get_by_username(username)
        if row is None or not self.passwords.verify(password, row.password_hash):
            raise AuthError(AuthFailureKind.INVALID_CREDENTIALS)

        ban = next((b for b in row.bans if b.is_active()), None)
        if ban is None:
            ban = await self.repo.active_ban(row.penguin_id)

        return AuthSuccess(
            penguin_id=row.penguin_id,
            username=row.username,
            swid=row.swid,
            email=row.email,
            capability=self._resolve_capability(nick),
            active_ban=ban,
        )

    async def complete_login(self, success: AuthSuccess) -> LoginSuccessPacket:
        """Mint confirm + build typed login success (caller sends / disconnects)."""
        if success.active_ban is not None and success.active_ban.is_active():
            raise success.active_ban.to_active_error()

        token = secrets.token_urlsafe(24)
        await self.presence.mint_confirm(
            success.penguin_id,
            token,
            capability=success.capability,
        )
        endpoints = await self.worlds.list_endpoints()
        return build_login_success(success, confirm_token=token, endpoints=endpoints)

    def _resolve_capability(self, nick: str) -> Capability:
        if self.client_mode is ClientMode.AS2:
            return Capability.AS2
        if self.client_mode is ClientMode.AS3:
            return Capability.AS3
        return sniff_capability(nick)


def build_login_success(
    success: AuthSuccess,
    *,
    confirm_token: str,
    endpoints: list[WorldEndpoint],
) -> LoginSuccessPacket:
    world_bars = WorldDirectory.encode_world_bars(endpoints)
    email = success.email or ""
    return LoginSuccessPacket(
        penguin_id=success.penguin_id,
        confirm_token=confirm_token,
        world_bars=world_bars,
        capability=success.capability,
        swid=success.swid,
        login_key=confirm_token,
        email_masked=mask_email(email),
    )


def mask_email(email: str) -> str:
    if not email or "@" not in email:
        return ""
    local, _, domain = email.partition("@")
    if not local:
        return f"***@{domain}"
    return f"{local[0]}***@{domain}"
