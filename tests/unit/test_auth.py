"""Argon2id auth, Redis confirm bridge, profile-backed join."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest

from timesio.auth.dto import WorldEndpoint
from timesio.auth.passwords import PasswordHasher
from timesio.auth.player_load import PlayerLoader
from timesio.auth.repository import MemoryAuthRepository
from timesio.auth.service import AuthService, mask_email
from timesio.auth.worlds import WorldDirectory
from timesio.domain.presence import PresenceService
from timesio.domain.session import memory_session
from timesio.domain.world import WorldEngine
from timesio.enums import (
    AuthFailureKind,
    Capability,
    ClientMode,
    ConnectionPhase,
    LoginArena,
    ModeratorLevel,
)
from timesio.errors import AuthError, BanActiveError, WireError
from timesio.infra.config import Settings
from timesio.infra.redis import FakeRedis
from timesio.moderation import BanRecord
from timesio.protocol.codec import decode_packet
from timesio.protocol.handlers import build_world_router
from timesio.protocol.packets import LoginSuccessPacket
from timesio.protocol.router import HandlerDeps


def test_password_hasher_argon2id_roundtrip() -> None:
    hasher = PasswordHasher()
    digest = hasher.hash("s3cret")
    assert digest.startswith("$argon2id$")
    assert hasher.verify("s3cret", digest) is True
    assert hasher.verify("nope", digest) is False


def test_login_success_packet_as2_as3() -> None:
    as2 = LoginSuccessPacket(
        penguin_id=9,
        confirm_token="tok",
        world_bars="1,Times,127.0.0.1,9875,0",
        capability=Capability.AS2,
        friends_worlds="",
    )
    assert as2.encode() == "%xt%l%-1%9%tok%%1,Times,127.0.0.1,9875,0%"

    as3 = LoginSuccessPacket(
        penguin_id=9,
        confirm_token="tok",
        world_bars="1,Times,127.0.0.1,9875,0",
        capability=Capability.AS3,
        swid="{SWID}",
        login_key="tok",
        email_masked="a***@ex.com",
    )
    assert as3.encode() == "%xt%l%-1%9|{SWID}%tok%tok%1,Times,127.0.0.1,9875,0%a***@ex.com%"


def test_mask_email() -> None:
    assert mask_email("alice@example.com") == "a***@example.com"
    assert mask_email("") == ""


def test_world_endpoint_bar_token() -> None:
    endpoint = WorldEndpoint(
        world_id="1",
        name="Times",
        host="127.0.0.1",
        port=9875,
        population=3,
    )
    assert endpoint.bar_token() == "1,Times,127.0.0.1,9875,3"
    assert WorldDirectory.encode_world_bars([endpoint]) == endpoint.bar_token()


@pytest.mark.asyncio
async def test_auth_service_success_and_confirm_mint() -> None:
    hasher = PasswordHasher()
    repo = MemoryAuthRepository()
    repo.put(
        penguin_id=42,
        username="Dot",
        password_hash=hasher.hash("hunter2"),
        swid="{ABC}",
        nickname="Dot",
        email="dot@times.io",
    )
    redis = FakeRedis()
    presence = PresenceService(redis=redis, world_id="1")
    settings = Settings()
    auth = AuthService(
        repo=repo,
        presence=presence,
        worlds=WorldDirectory.from_settings(settings, presence=presence),
        passwords=hasher,
    )

    success = await auth.authenticate(nick="Dot", password="hunter2", arena=LoginArena.W1.value)
    assert success.penguin_id == 42
    assert success.capability is Capability.AS2  # no | in nick

    packet = await auth.complete_login(success)
    assert isinstance(packet, LoginSuccessPacket)
    assert packet.penguin_id == 42
    assert "1,Times," in packet.world_bars
    assert await presence.consume_confirm(42, packet.confirm_token) is Capability.AS2


@pytest.mark.asyncio
async def test_auth_service_bad_password_and_arena() -> None:
    hasher = PasswordHasher()
    repo = MemoryAuthRepository()
    repo.put(
        penguin_id=1,
        username="a",
        password_hash=hasher.hash("ok"),
        swid="{S}",
        nickname="a",
    )
    redis = FakeRedis()
    presence = PresenceService(redis=redis, world_id="1")
    auth = AuthService(
        repo=repo,
        presence=presence,
        worlds=WorldDirectory.from_settings(Settings(), presence=presence),
        passwords=hasher,
    )

    with pytest.raises(AuthError) as bad:
        await auth.authenticate(nick="a", password="wrong", arena="w1")
    assert bad.value.kind is AuthFailureKind.INVALID_CREDENTIALS
    assert bad.value.wire is WireError.LOGIN_FAIL

    with pytest.raises(AuthError) as arena:
        await auth.authenticate(nick="a", password="ok", arena="nope")
    assert arena.value.kind is AuthFailureKind.ARENA_DENIED


@pytest.mark.asyncio
async def test_auth_service_ban_blocks_complete_login() -> None:
    hasher = PasswordHasher()
    repo = MemoryAuthRepository()
    ban = BanRecord(
        penguin_id=5,
        starts_at=datetime.now(UTC) - timedelta(hours=1),
        ends_at=datetime.now(UTC) + timedelta(hours=2),
    )
    repo.put(
        penguin_id=5,
        username="banned",
        password_hash=hasher.hash("x"),
        swid="{B}",
        nickname="banned",
        bans=[ban],
    )
    redis = FakeRedis()
    presence = PresenceService(redis=redis, world_id="1")
    auth = AuthService(
        repo=repo,
        presence=presence,
        worlds=WorldDirectory.from_settings(Settings(), presence=presence),
        passwords=hasher,
    )
    success = await auth.authenticate(nick="banned", password="x", arena="w1")
    with pytest.raises(BanActiveError) as exc:
        await auth.complete_login(success)
    assert exc.value.wire is WireError.BAN_HOURS


@pytest.mark.asyncio
async def test_join_server_consumes_confirm_and_loads_profile() -> None:
    hasher = PasswordHasher()
    repo = MemoryAuthRepository()
    repo.put(
        penguin_id=7,
        username="Seven",
        password_hash=hasher.hash("pw"),
        swid="{7}",
        nickname="Seven",
        moderator=ModeratorLevel.MODERATOR,
        is_member=True,
        member_days=10,
    )
    redis = FakeRedis()
    presence = PresenceService(redis=redis, world_id="1")
    await presence.mint_confirm(7, "join-tok", capability=Capability.AS3)
    loader = PlayerLoader(repo=repo)
    engine = WorldEngine(world_id="1", capacity=50, presence=presence)
    session = memory_session("s")
    router = build_world_router()
    deps = HandlerDeps().bind(session, engine, loader, presence)

    ok = await router.dispatch(
        ConnectionPhase.WORLD_PRE_JS,
        decode_packet("%xt%j%js%-1%7%join-tok%"),
        deps,
        session=session,
    )
    assert ok is True
    assert session.player is not None
    assert session.player.nickname == "Seven"
    assert session.player.moderator is ModeratorLevel.MODERATOR
    assert session.player.is_member is True
    assert session.player.capability is Capability.AS3
    assert session.xt_enabled is True
    # confirm single-use
    assert await presence.consume_confirm(7, "join-tok") is None


@pytest.mark.asyncio
async def test_join_server_rejects_fabricated_without_confirm() -> None:
    engine = WorldEngine(world_id="1", capacity=50)
    session = memory_session("s")
    router = build_world_router()
    deps = HandlerDeps().bind(session, engine)

    ok = await router.dispatch(
        ConnectionPhase.WORLD_PRE_JS,
        decode_packet("%xt%j%js%-1%99%"),
        deps,
        session=session,
    )
    assert ok is True
    assert session.player is None
    assert any(p == WireError.LOGIN_FAIL.as_packet().encode() for p in session.outbound)


@pytest.mark.asyncio
async def test_as3_nick_sniff_on_login() -> None:
    hasher = PasswordHasher()
    repo = MemoryAuthRepository()
    repo.put(
        penguin_id=3,
        username="Pipe",
        password_hash=hasher.hash("pw"),
        swid="{P}",
        nickname="Pipe",
    )
    redis = FakeRedis()
    presence = PresenceService(redis=redis, world_id="1")
    auth = AuthService(
        repo=repo,
        presence=presence,
        worlds=WorldDirectory.from_settings(Settings(), presence=presence),
        passwords=hasher,
    )
    success = await auth.authenticate(nick="Pipe|extra", password="pw", arena="w1")
    assert success.capability is Capability.AS3


@pytest.mark.asyncio
async def test_mono_client_mode_as2_ignores_pipe_nick() -> None:
    hasher = PasswordHasher()
    repo = MemoryAuthRepository()
    repo.put(
        penguin_id=8,
        username="Mono",
        password_hash=hasher.hash("pw"),
        swid="{M}",
        nickname="Mono",
    )
    redis = FakeRedis()
    presence = PresenceService(redis=redis, world_id="1")
    auth = AuthService(
        repo=repo,
        presence=presence,
        worlds=WorldDirectory.from_settings(Settings(), presence=presence),
        passwords=hasher,
        client_mode=ClientMode.AS2,
    )
    success = await auth.authenticate(nick="Mono|as3hint", password="pw", arena="w1")
    assert success.capability is Capability.AS2


@pytest.mark.asyncio
async def test_mono_client_mode_as3_without_pipe() -> None:
    hasher = PasswordHasher()
    repo = MemoryAuthRepository()
    repo.put(
        penguin_id=9,
        username="Force",
        password_hash=hasher.hash("pw"),
        swid="{F}",
        nickname="Force",
    )
    redis = FakeRedis()
    presence = PresenceService(redis=redis, world_id="1")
    auth = AuthService(
        repo=repo,
        presence=presence,
        worlds=WorldDirectory.from_settings(Settings(), presence=presence),
        passwords=hasher,
        client_mode=ClientMode.AS3,
    )
    success = await auth.authenticate(nick="Force", password="pw", arena="w1")
    assert success.capability is Capability.AS3
