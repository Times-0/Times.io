"""Admin FastAPI routes: auth gate, catalog invalidate, coins, lookup, kick."""

from __future__ import annotations

import base64

import pytest
from httpx import ASGITransport, AsyncClient

from timesio.admin import (
    StaffAdminAuth,
    StubAdminAuth,
    create_admin_app,
)
from timesio.auth.passwords import PasswordHasher
from timesio.auth.repository import MemoryAuthRepository
from timesio.content import ContentCatalogService, MemoryCatalogRepository
from timesio.domain.economy import EconomyService, MemoryEconomyStore
from timesio.domain.friends import FriendService, MemoryFriendStore
from timesio.domain.moderation_tools import ModerationToolsService
from timesio.domain.player import PlayerRuntime
from timesio.domain.presence import PresenceService
from timesio.domain.registry import RedisWorldRegistry
from timesio.domain.session import memory_session
from timesio.enums import (
    CoinLedgerReason,
    FriendshipStatus,
    ModerationToolStatus,
    ModeratorLevel,
    SyncChannel,
    SyncMode,
)
from timesio.infra.config import Settings
from timesio.infra.rate_limit import MemoryRateLimiter, default_admin_policy
from timesio.infra.redis import FakeRedis
from timesio.sync import SyncDispatcher


def _basic(user: str, password: str) -> dict[str, str]:
    token = base64.b64encode(f"{user}:{password}".encode()).decode()
    return {"Authorization": f"Basic {token}"}


def _app(**kwargs: object):
    settings = kwargs.pop("settings", Settings(world_id="42"))
    assert isinstance(settings, Settings)
    return create_admin_app(settings, **kwargs)  # type: ignore[arg-type]


@pytest.mark.asyncio
async def test_admin_health_open() -> None:
    app = _app()
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        resp = await client.get("/health")
    assert resp.status_code == 200
    assert resp.json() == {"status": "ok", "world_id": "42"}


@pytest.mark.asyncio
async def test_admin_routes_require_auth() -> None:
    economy = EconomyService(store=MemoryEconomyStore())
    sync = SyncDispatcher(mode=SyncMode.EVENTS)
    await sync.start()
    app = _app(economy=economy, sync=sync)
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        assert (await client.get("/v1/penguins/1")).status_code == 401
        assert (await client.post("/v1/catalog/invalidate")).status_code == 401
        assert (
            await client.post(
                "/v1/penguins/1/coins/credit",
                json={"amount": 10},
            )
        ).status_code == 401
        assert (
            await client.post(
                "/v1/penguins/1/coins/debit",
                json={"amount": 1},
            )
        ).status_code == 401
        assert (await client.post("/v1/penguins/1/kick")).status_code == 401
        assert (await client.get("/v1/penguins/1/friends")).status_code == 401
        assert (await client.get("/v1/penguins/1/friends/2/jump-target")).status_code == 401


@pytest.mark.asyncio
async def test_stub_auth_rejects_bad_password() -> None:
    app = _app(auth=StubAdminAuth(username="admin", password="secret"))
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        resp = await client.get("/v1/penguins/1", headers=_basic("admin", "wrong"))
    assert resp.status_code == 401
    assert resp.json()["detail"] == "invalid admin credentials"


@pytest.mark.asyncio
async def test_admin_auth_rate_limited() -> None:
    limiter = MemoryRateLimiter(policy=default_admin_policy(limit=1, window_seconds=60.0))
    app = _app(auth=StubAdminAuth(), rate_limiter=limiter)
    transport = ASGITransport(app=app)
    headers = _basic("admin", "admin")
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        first = await client.get("/v1/penguins/1", headers=headers)
        second = await client.get("/v1/penguins/1", headers=headers)
    assert first.status_code == 404
    assert second.status_code == 429
    assert second.json()["detail"] == "admin rate limit exceeded"


@pytest.mark.asyncio
async def test_admin_penguin_not_found_on_fake_db() -> None:
    app = _app(auth=StubAdminAuth())
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        resp = await client.get("/v1/penguins/1", headers=_basic("admin", "admin"))
    assert resp.status_code == 404


@pytest.mark.asyncio
async def test_staff_auth_requires_argon2_and_staff_role() -> None:
    hasher = PasswordHasher()
    repo = MemoryAuthRepository()
    repo.put(
        penguin_id=1,
        username="mod",
        password_hash=hasher.hash("pass"),
        swid="{mod}",
        nickname="Mod",
        moderator=ModeratorLevel.MODERATOR,
    )
    repo.put(
        penguin_id=2,
        username="civ",
        password_hash=hasher.hash("pass"),
        swid="{civ}",
        nickname="Civ",
        moderator=ModeratorLevel.NONE,
    )
    auth = StaffAdminAuth(repo=repo, passwords=hasher)
    app = _app(auth=auth)
    transport = ASGITransport(app=app)
    headers_ok = _basic("mod", "pass")
    headers_civ = _basic("civ", "pass")
    headers_bad = _basic("mod", "nope")
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        assert (await client.get("/v1/penguins/9", headers=headers_bad)).status_code == 401
        assert (await client.get("/v1/penguins/9", headers=headers_civ)).status_code == 401
        assert (await client.get("/v1/penguins/9", headers=headers_civ)).json()[
            "detail"
        ] == "admin staff role required"
        # Authenticated staff still 404s on FakePostgres — gate passed.
        assert (await client.get("/v1/penguins/9", headers=headers_ok)).status_code == 404


@pytest.mark.asyncio
async def test_catalog_invalidate_via_content_catalog_service() -> None:
    sync = SyncDispatcher(mode=SyncMode.BOTH)
    await sync.start()
    catalog = ContentCatalogService(repository=MemoryCatalogRepository(), sync=sync)
    catalog.bind_sync(sync)
    seen: list[str] = []

    async def on_invalidate(channel: str, _payload: str) -> None:
        seen.append(channel)

    sync.subscribe(on_invalidate)

    app = _app(auth=StubAdminAuth(), catalog=catalog, sync=sync)
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        resp = await client.post(
            "/v1/catalog/invalidate",
            headers=_basic("admin", "admin"),
            json={"channel": SyncChannel.CATALOG_ITEMS.value},
        )
    assert resp.status_code == 200
    assert resp.json() == {
        "status": "ok",
        "channel": SyncChannel.CATALOG_ITEMS.value,
    }
    assert SyncChannel.CATALOG_ITEMS.value in seen
    assert any(e.channel == SyncChannel.CATALOG_ITEMS.value for e in sync.events())


@pytest.mark.asyncio
async def test_catalog_invalidate_defaults_to_catalog_all() -> None:
    sync = SyncDispatcher(mode=SyncMode.EVENTS)
    await sync.start()
    app = _app(auth=StubAdminAuth(), sync=sync)
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        resp = await client.post(
            "/v1/catalog/invalidate",
            headers=_basic("admin", "admin"),
        )
    assert resp.status_code == 200
    assert resp.json()["channel"] == SyncChannel.CATALOG_ALL.value
    assert sync.events()[-1].channel == SyncChannel.CATALOG_ALL.value


@pytest.mark.asyncio
async def test_catalog_invalidate_unavailable_without_sync() -> None:
    app = _app(auth=StubAdminAuth())
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        resp = await client.post(
            "/v1/catalog/invalidate",
            headers=_basic("admin", "admin"),
        )
    assert resp.status_code == 503


@pytest.mark.asyncio
async def test_coins_credit_and_debit() -> None:
    store = MemoryEconomyStore()
    economy = EconomyService(store=store)
    app = _app(auth=StubAdminAuth(), economy=economy)
    transport = ASGITransport(app=app)
    headers = _basic("admin", "admin")
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        credit = await client.post(
            "/v1/penguins/7/coins/credit",
            headers=headers,
            json={"amount": 50, "reason": CoinLedgerReason.ADMIN_ADJUST.value},
        )
        assert credit.status_code == 200
        assert credit.json() == {
            "penguin_id": 7,
            "delta": 50,
            "balance_after": 50,
            "reason": CoinLedgerReason.ADMIN_ADJUST.value,
        }

        debit = await client.post(
            "/v1/penguins/7/coins/debit",
            headers=headers,
            json={"amount": 20},
        )
        assert debit.status_code == 200
        assert debit.json()["balance_after"] == 30
        assert debit.json()["delta"] == -20

        broke = await client.post(
            "/v1/penguins/7/coins/debit",
            headers=headers,
            json={"amount": 999},
        )
        assert broke.status_code == 409
        assert broke.json()["detail"]["error"] == "insufficient_funds"
        assert await economy.balance(7) == 30


@pytest.mark.asyncio
async def test_coins_unavailable_without_economy() -> None:
    app = _app(auth=StubAdminAuth())
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        resp = await client.post(
            "/v1/penguins/1/coins/credit",
            headers=_basic("admin", "admin"),
            json={"amount": 1},
        )
    assert resp.status_code == 503


@pytest.mark.asyncio
async def test_admin_kick_hook() -> None:
    sessions: dict[int, object] = {}
    target = memory_session("t", PlayerRuntime(penguin_id=5, nickname="target"))
    sessions[5] = target

    async def disconnect(session: object) -> None:
        close = getattr(session, "close", None)
        if close is not None:
            await close()

    tools = ModerationToolsService(
        find_session=lambda pid: sessions.get(pid),  # type: ignore[arg-type,return-value]
        disconnect=disconnect,  # type: ignore[arg-type]
        sessions=sessions,  # type: ignore[arg-type]
    )
    auth = StubAdminAuth(penguin_id=99)
    app = _app(auth=auth, mod_tools=tools)
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        missing = await client.post(
            "/v1/penguins/404/kick",
            headers=_basic("admin", "admin"),
        )
        assert missing.status_code == 200
        assert missing.json()["status"] == ModerationToolStatus.TARGET_MISSING.value

        ok = await client.post(
            "/v1/penguins/5/kick",
            headers=_basic("admin", "admin"),
            json={"reason": "admin"},
        )
    assert ok.status_code == 200
    body = ok.json()
    assert body["status"] == ModerationToolStatus.OK.value
    assert body["target_id"] == 5
    assert body["actor_id"] == 99
    assert target.closed is True


@pytest.mark.asyncio
async def test_kick_unavailable_without_mod_tools() -> None:
    app = _app(auth=StubAdminAuth())
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        resp = await client.post(
            "/v1/penguins/1/kick",
            headers=_basic("admin", "admin"),
        )
    assert resp.status_code == 503


@pytest.mark.asyncio
async def test_friends_unavailable_without_service() -> None:
    app = _app(auth=StubAdminAuth())
    transport = ASGITransport(app=app)
    headers = _basic("admin", "admin")
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        listed = await client.get("/v1/penguins/1/friends", headers=headers)
        jump = await client.get(
            "/v1/penguins/1/friends/2/jump-target",
            headers=headers,
        )
    assert listed.status_code == 503
    assert jump.status_code == 503


@pytest.mark.asyncio
async def test_friends_list_and_jump_target() -> None:
    redis = FakeRedis()
    presence = PresenceService(redis=redis, world_id="blizzard")
    registry = RedisWorldRegistry(redis=redis)
    await registry.register(
        "blizzard",
        "10.0.0.2",
        9875,
        name="Blizzard",
        capacity=200,
    )
    await presence.join_world(20)
    await presence.set_place(20, "814")

    store = MemoryFriendStore()
    await store.upsert_edge(10, 20, FriendshipStatus.ACCEPTED)
    friends = FriendService(store=store, presence=presence, registry=registry)
    app = _app(auth=StubAdminAuth(), friends=friends)
    transport = ASGITransport(app=app)
    headers = _basic("admin", "admin")

    async with AsyncClient(transport=transport, base_url="http://test") as client:
        listed = await client.get("/v1/penguins/10/friends", headers=headers)
        assert listed.status_code == 200
        body = listed.json()
        assert body["penguin_id"] == 10
        assert body["friends"] == [
            {
                "friend_id": 20,
                "status": "accepted",
                "online": True,
                "place": "814",
                "world_id": "blizzard",
            }
        ]

        jump = await client.get(
            "/v1/penguins/10/friends/20/jump-target",
            headers=headers,
        )
        assert jump.status_code == 200
        assert jump.json() == {
            "penguin_id": 10,
            "friend_id": 20,
            "online": True,
            "world_id": "blizzard",
            "host": "10.0.0.2",
            "port": 9875,
            "place": "814",
            "world_name": "Blizzard",
        }

        missing = await client.get(
            "/v1/penguins/10/friends/99/jump-target",
            headers=headers,
        )
        assert missing.status_code == 404


@pytest.mark.asyncio
async def test_settings_stub_credentials_used_by_default() -> None:
    settings = Settings(
        world_id="9",
        admin_username="ops",
        admin_password="s3cret",
        admin_auth_mode="stub",
    )
    app = create_admin_app(settings)
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        bad = await client.get("/v1/penguins/1", headers=_basic("admin", "admin"))
        good = await client.get("/v1/penguins/1", headers=_basic("ops", "s3cret"))
    assert bad.status_code == 401
    assert good.status_code == 404
