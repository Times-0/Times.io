"""Firebase auth / presence bridge stubs (no live credentials)."""

from __future__ import annotations

import pytest

from timesio.domain.firebase_bridge import (
    FIRE_NICK_PREFIX,
    FirebaseBridgeError,
    FirebaseTokenClaims,
    FireLoginRequest,
    MemoryFirebasePresence,
    StubFirebaseAuth,
    is_fire_nick,
    stub_uid_for_penguin,
)
from timesio.enums import FirebaseAuthStubStatus, FriendsCpPresenceState


def test_fire_nick_helpers() -> None:
    assert is_fire_nick(f"{FIRE_NICK_PREFIX}abc")
    assert not is_fire_nick("normal_user")
    assert stub_uid_for_penguin(42) == "stub-uid-42"
    with pytest.raises(FirebaseBridgeError):
        stub_uid_for_penguin(0)


def test_fire_login_request_rejects_non_fire_nick() -> None:
    with pytest.raises(ValueError, match=r"\$fire"):
        FireLoginRequest(nick="alice", id_token="stub:1")


@pytest.mark.asyncio
async def test_stub_auth_accepts_stub_token_but_defers_login() -> None:
    auth = StubFirebaseAuth()
    claims = await auth.verify_id_token("stub:7")
    assert claims.uid == "stub-uid-7"
    assert claims.penguin_id == 7

    result = await auth.attempt_fire_login(FireLoginRequest(nick="$fire", id_token="stub:7"))
    assert result.status is FirebaseAuthStubStatus.DEFERRED
    assert result.claims is not None
    assert result.claims.penguin_id == 7
    assert "deferred" in result.detail.lower()


@pytest.mark.asyncio
async def test_stub_auth_rejects_unknown_token() -> None:
    auth = StubFirebaseAuth()
    with pytest.raises(FirebaseBridgeError, match="not recognized"):
        await auth.verify_id_token("eyJhbGciOiJSUzI1NiIsInR5cCI6IkpXVCJ9.live")

    result = await auth.attempt_fire_login(FireLoginRequest(nick="$fire", id_token="not-a-stub"))
    assert result.status is FirebaseAuthStubStatus.REJECTED


@pytest.mark.asyncio
async def test_stub_auth_registered_token() -> None:
    auth = StubFirebaseAuth()
    auth.register_stub_token(
        "custom",
        FirebaseTokenClaims(uid="stub-uid-9", email="a@b.c", penguin_id=9),
    )
    claims = await auth.verify_id_token("custom")
    assert claims.email == "a@b.c"


@pytest.mark.asyncio
async def test_memory_firebase_presence_roundtrip() -> None:
    store = MemoryFirebasePresence()
    online = await store.set_connected(
        "stub-uid-5",
        5,
        world_id="blizzard",
        place="100",
    )
    assert online.state is FriendsCpPresenceState.ONLINE
    assert await store.get("stub-uid-5") == online
    assert await store.get_by_penguin(5) == online

    offline = await store.set_disconnected("stub-uid-5")
    assert offline is not None
    assert offline.state is FriendsCpPresenceState.OFFLINE
    assert await store.set_disconnected("missing") is None
