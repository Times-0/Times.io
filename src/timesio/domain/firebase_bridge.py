"""Firebase auth / presence bridge stubs — no credentials, no firebase-admin.

Times.io auth is Argon2id + Redis confirm. Timeline's optional ``$fire`` nick
path and Firebase RTDB presence remain deferred. These ports freeze the
boundary so a future product decision can plug a real adapter without touching
domain login or FriendService.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Protocol

from pydantic import BaseModel, ConfigDict, Field, field_validator

from timesio.enums import FirebaseAuthStubStatus, FriendsCpPresenceState
from timesio.errors import DomainError

FIRE_NICK_PREFIX = "$fire"


class FirebaseBridgeError(DomainError):
    """Firebase bridge domain failure (stubs never talk to Google)."""


class FirebaseTokenClaims(BaseModel):
    """Normalized claims a real verifier would return — stub-shaped only."""

    model_config = ConfigDict(frozen=True)

    uid: str = Field(min_length=1, max_length=128)
    email: str | None = None
    email_verified: bool = False
    penguin_id: int | None = Field(default=None, ge=1)


class FirebasePresenceRecord(BaseModel):
    """RTDB-style presence row mirrored from Redis (never written to Firebase)."""

    model_config = ConfigDict(frozen=True)

    uid: str = Field(min_length=1, max_length=128)
    penguin_id: int = Field(ge=1)
    state: FriendsCpPresenceState = FriendsCpPresenceState.OFFLINE
    world_id: str | None = None
    place: str | None = None


class FireLoginRequest(BaseModel):
    """Parsed ``$fire`` login nick + id-token pword (deferred path)."""

    model_config = ConfigDict(frozen=True)

    nick: str
    id_token: str = Field(min_length=1, max_length=4096)

    @field_validator("nick")
    @classmethod
    def _must_be_fire_nick(cls, value: str) -> str:
        if not is_fire_nick(value):
            raise ValueError("nick is not a $fire Firebase login marker")
        return value


class FireLoginStubResult(BaseModel):
    """Outcome of the deferred ``$fire`` login stub (always non-live)."""

    model_config = ConfigDict(frozen=True)

    status: FirebaseAuthStubStatus
    claims: FirebaseTokenClaims | None = None
    detail: str = ""


def is_fire_nick(nick: str) -> bool:
    """True when login nick uses the deferred Firebase ``$fire`` marker."""
    return nick.startswith(FIRE_NICK_PREFIX)


def stub_uid_for_penguin(penguin_id: int) -> str:
    """Deterministic stub Firebase uid — never a real project identity."""
    if penguin_id < 1:
        raise FirebaseBridgeError("invalid penguin id for stub uid")
    return f"stub-uid-{penguin_id}"


class FirebaseAuthPort(Protocol):
    """Verify Firebase ID tokens. Stub adapters never call Google."""

    async def verify_id_token(self, token: str) -> FirebaseTokenClaims: ...


class FirebasePresencePort(Protocol):
    """Mirror online/offline into a Firebase-shaped presence store (local only)."""

    async def set_connected(
        self,
        uid: str,
        penguin_id: int,
        *,
        world_id: str | None = None,
        place: str | None = None,
    ) -> FirebasePresenceRecord: ...

    async def set_disconnected(self, uid: str) -> FirebasePresenceRecord | None: ...

    async def get(self, uid: str) -> FirebasePresenceRecord | None: ...

    async def get_by_penguin(self, penguin_id: int) -> FirebasePresenceRecord | None: ...


@dataclass(slots=True)
class StubFirebaseAuth:
    """In-memory / canned verifier — refuses live credentials by design.

    Accepts only tokens of the form ``stub:<penguin_id>`` (tests). Any other
    token returns :attr:`FirebaseAuthStubStatus.DEFERRED` via
    :meth:`attempt_fire_login` and raises from :meth:`verify_id_token`.
    """

    allowed: dict[str, FirebaseTokenClaims] = field(default_factory=dict)

    def register_stub_token(self, token: str, claims: FirebaseTokenClaims) -> None:
        self.allowed[token] = claims

    async def verify_id_token(self, token: str) -> FirebaseTokenClaims:
        claims = self.allowed.get(token)
        if claims is None:
            # Also accept ``stub:<id>`` without pre-registration for tests.
            if token.startswith("stub:"):
                raw = token.removeprefix("stub:")
                if raw.isdigit() and int(raw) >= 1:
                    penguin_id = int(raw)
                    return FirebaseTokenClaims(
                        uid=stub_uid_for_penguin(penguin_id),
                        penguin_id=penguin_id,
                    )
            raise FirebaseBridgeError("firebase id token not recognized by stub")
        return claims

    async def attempt_fire_login(self, request: FireLoginRequest) -> FireLoginStubResult:
        """Deferred ``$fire`` path — never mints a Times.io session."""
        try:
            claims = await self.verify_id_token(request.id_token)
        except FirebaseBridgeError as exc:
            return FireLoginStubResult(
                status=FirebaseAuthStubStatus.REJECTED,
                detail=str(exc),
            )
        return FireLoginStubResult(
            status=FirebaseAuthStubStatus.DEFERRED,
            claims=claims,
            detail="firebase $fire login is deferred; Argon2id auth remains SoR",
        )


@dataclass
class MemoryFirebasePresence:
    """Process-local Firebase presence mirror (no network, no secrets)."""

    by_uid: dict[str, FirebasePresenceRecord] = field(default_factory=dict)
    uid_by_penguin: dict[int, str] = field(default_factory=dict)

    async def set_connected(
        self,
        uid: str,
        penguin_id: int,
        *,
        world_id: str | None = None,
        place: str | None = None,
    ) -> FirebasePresenceRecord:
        if not uid or penguin_id < 1:
            raise FirebaseBridgeError("invalid firebase presence identity")
        record = FirebasePresenceRecord(
            uid=uid,
            penguin_id=penguin_id,
            state=FriendsCpPresenceState.ONLINE,
            world_id=world_id,
            place=place,
        )
        self.by_uid[uid] = record
        self.uid_by_penguin[penguin_id] = uid
        return record

    async def set_disconnected(self, uid: str) -> FirebasePresenceRecord | None:
        current = self.by_uid.get(uid)
        if current is None:
            return None
        offline = FirebasePresenceRecord(
            uid=uid,
            penguin_id=current.penguin_id,
            state=FriendsCpPresenceState.OFFLINE,
            world_id=None,
            place=None,
        )
        self.by_uid[uid] = offline
        return offline

    async def get(self, uid: str) -> FirebasePresenceRecord | None:
        return self.by_uid.get(uid)

    async def get_by_penguin(self, penguin_id: int) -> FirebasePresenceRecord | None:
        uid = self.uid_by_penguin.get(penguin_id)
        if uid is None:
            return None
        return self.by_uid.get(uid)


__all__ = [
    "FIRE_NICK_PREFIX",
    "FireLoginRequest",
    "FireLoginStubResult",
    "FirebaseAuthPort",
    "FirebaseBridgeError",
    "FirebasePresencePort",
    "FirebasePresenceRecord",
    "FirebaseTokenClaims",
    "MemoryFirebasePresence",
    "StubFirebaseAuth",
    "is_fire_nick",
    "stub_uid_for_penguin",
]
