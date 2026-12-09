"""FastAPI Admin API: auth gate, catalog invalidate, coins, player lookup, kick."""

from __future__ import annotations

from typing import Any

from fastapi import Depends, FastAPI, HTTPException, status
from fastapi.security import HTTPBasic, HTTPBasicCredentials
from sqlalchemy import select
from sqlalchemy.orm import selectinload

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
from timesio.auth.repository import PostgresAuthRepository
from timesio.content.service import ContentCatalogService
from timesio.domain.economy import EconomyService
from timesio.domain.friends import FriendService
from timesio.domain.moderation_tools import ModerationToolsService
from timesio.enums import ModeratorLevel, SyncChannel, SyncMode
from timesio.errors import InsufficientFundsError
from timesio.infra.config import Settings
from timesio.infra.postgres import FakePostgres, PostgresPort
from timesio.infra.rate_limit import RateLimiter, build_rate_limiter, default_admin_policy
from timesio.infra.redis import RedisPort
from timesio.sync import SyncDispatcher

_basic = HTTPBasic(auto_error=False)


def _default_auth(settings: Settings, postgres: PostgresPort | FakePostgres) -> AdminAuth:
    if settings.admin_auth_mode == AdminAuthMode.STAFF.value:
        if isinstance(postgres, FakePostgres):
            raise TypeError("admin_auth_mode=staff requires a real PostgresPort")
        return StaffAdminAuth(repo=PostgresAuthRepository(postgres=postgres))
    return StubAdminAuth(
        username=settings.admin_username,
        password=settings.admin_password,
    )


def create_admin_app(
    settings: Settings,
    postgres: PostgresPort | None = None,
    *,
    auth: AdminAuth | None = None,
    economy: EconomyService | None = None,
    catalog: ContentCatalogService | None = None,
    sync: SyncDispatcher | None = None,
    mod_tools: ModerationToolsService | None = None,
    friends: FriendService | None = None,
    redis: RedisPort | None = None,
    rate_limiter: RateLimiter | None = None,
) -> FastAPI:
    """Build the admin ASGI app.

    Defaults to :class:`StubAdminAuth` + :class:`FakePostgres` for tests / local
    boot. Inject ``economy``, ``catalog``/``sync``, ``mod_tools``, and ``friends``
    when the world process wires the live services.

    Auth attempts are rate-limited (fail-closed by default) when a limiter is
    provided or can be built from ``redis`` / in-memory settings defaults.
    """
    db: PostgresPort | FakePostgres = postgres if postgres is not None else FakePostgres()
    gate: AdminAuth = auth if auth is not None else _default_auth(settings, db)
    sync_bus = sync
    if sync_bus is None and catalog is not None and catalog.sync is not None:
        sync_bus = catalog.sync
    if sync_bus is None and not isinstance(db, FakePostgres):
        # Standalone admin + real SoR: notify-capable dispatcher for LISTEN/NOTIFY.
        sync_bus = SyncDispatcher(mode=SyncMode(settings.sync_mode))
        if sync_bus.uses_db_listen:
            sync_bus.attach_postgres_dsn(settings.validated_postgres_dsn())
    elif (
        sync_bus is not None
        and sync_bus.uses_db_listen
        and sync_bus.listen_bridge is None
        and not isinstance(db, FakePostgres)
    ):
        sync_bus.attach_postgres_dsn(settings.validated_postgres_dsn())

    admin_limiter = rate_limiter
    if admin_limiter is None:
        admin_limiter = build_rate_limiter(
            default_admin_policy(
                limit=settings.admin_rate_limit_max,
                window_seconds=settings.admin_rate_limit_window_seconds,
                algorithm=settings.admin_rate_limit_algorithm,
                fail_policy=settings.admin_rate_limit_fail_policy,
            ),
            redis=redis,
        )

    app = FastAPI(title="Times.io Admin", version="0.1.0")
    app.state.admin_auth = gate
    app.state.postgres = db
    app.state.economy = economy
    app.state.catalog = catalog
    app.state.sync = sync_bus
    app.state.mod_tools = mod_tools
    app.state.friends = friends
    app.state.settings = settings
    app.state.rate_limiter = admin_limiter

    async def require_admin(
        credentials: HTTPBasicCredentials | None = Depends(_basic),  # noqa: B008
    ) -> AdminPrincipal:
        if credentials is None:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="admin authentication required",
                headers={"WWW-Authenticate": "Basic"},
            )
        subject = credentials.username.casefold()
        if not await admin_limiter.allow(subject):
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail="admin rate limit exceeded",
                headers={"WWW-Authenticate": "Basic", "Retry-After": "60"},
            )
        try:
            return await gate.authenticate(credentials.username, credentials.password)
        except AdminAuthError as exc:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail=exc.detail,
                headers={"WWW-Authenticate": "Basic"},
            ) from exc

    admin_dep = Depends(require_admin)

    @app.get("/health", response_model=HealthResponse)
    async def health() -> HealthResponse:
        return HealthResponse(world_id=settings.world_id)

    @app.get("/v1/penguins/{penguin_id}", response_model=PenguinAdminView)
    async def get_penguin(
        penguin_id: int,
        _admin: AdminPrincipal = admin_dep,
    ) -> PenguinAdminView:
        async with db.session() as session:
            if session is None:
                raise HTTPException(status_code=404, detail="penguin not found")
            from timesio.infra.models import Membership, Penguin

            result = await session.execute(
                select(Penguin)
                .where(Penguin.id == penguin_id)
                .options(
                    selectinload(Penguin.profile),
                    selectinload(Penguin.coin_balance),
                    selectinload(Penguin.memberships),
                )
            )
            row: Any = result.scalar_one_or_none()
            if row is None:
                raise HTTPException(status_code=404, detail="penguin not found")
            profile = row.profile
            balance = row.coin_balance
            memberships: list[Membership] = list(row.memberships or [])
            is_member = any(m.is_active() for m in memberships)
            raw_mod = profile.moderator if profile is not None else 0
            try:
                moderator = ModeratorLevel(raw_mod)
            except ValueError:
                moderator = ModeratorLevel.NONE
            return PenguinAdminView(
                id=row.id,
                username=row.username,
                nickname=profile.nickname if profile is not None else row.username,
                coins_balance=balance.balance if balance is not None else 0,
                moderator=moderator,
                is_member=is_member,
            )

    @app.post("/v1/catalog/invalidate", response_model=CatalogInvalidateResponse)
    async def invalidate_catalog(
        _admin: AdminPrincipal = admin_dep,
        body: CatalogInvalidateRequest | None = None,
    ) -> CatalogInvalidateResponse:
        channel = body.channel if body is not None else SyncChannel.CATALOG_ALL
        await _publish_catalog_invalidate(
            channel,
            catalog=catalog,
            sync=sync_bus,
        )
        return CatalogInvalidateResponse(channel=channel)

    @app.post(
        "/v1/penguins/{penguin_id}/coins/credit",
        response_model=CoinMutationResponse,
    )
    async def credit_coins(
        penguin_id: int,
        body: CoinMutationRequest,
        _admin: AdminPrincipal = admin_dep,
    ) -> CoinMutationResponse:
        service = _require_economy(economy)
        try:
            entry = await service.credit(
                penguin_id,
                body.amount,
                reason=body.reason,
            )
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        return CoinMutationResponse(
            penguin_id=entry.penguin_id,
            delta=entry.delta,
            balance_after=entry.balance_after,
            reason=entry.reason,
        )

    @app.post(
        "/v1/penguins/{penguin_id}/coins/debit",
        response_model=CoinMutationResponse,
    )
    async def debit_coins(
        penguin_id: int,
        body: CoinMutationRequest,
        _admin: AdminPrincipal = admin_dep,
    ) -> CoinMutationResponse:
        service = _require_economy(economy)
        try:
            entry = await service.debit(
                penguin_id,
                body.amount,
                reason=body.reason,
            )
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        except InsufficientFundsError as exc:
            raise HTTPException(
                status_code=409,
                detail={
                    "error": "insufficient_funds",
                    "balance": exc.balance,
                    "required": exc.required,
                },
            ) from exc
        return CoinMutationResponse(
            penguin_id=entry.penguin_id,
            delta=entry.delta,
            balance_after=entry.balance_after,
            reason=entry.reason,
        )

    @app.post("/v1/penguins/{penguin_id}/kick", response_model=KickResponse)
    async def kick_penguin(
        penguin_id: int,
        principal: AdminPrincipal = admin_dep,
        body: KickRequest | None = None,
    ) -> KickResponse:
        del body  # reserved for future audit notes
        tools = mod_tools
        if tools is None:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="moderation tools not configured",
            )
        result = await tools.admin_kick(penguin_id, actor_id=principal.penguin_id)
        return KickResponse(
            status=result.status,
            action=result.action,
            target_id=result.target_id if result.target_id is not None else penguin_id,
            actor_id=result.actor_id,
        )

    @app.get(
        "/v1/penguins/{penguin_id}/friends",
        response_model=FriendListResponse,
    )
    async def list_friends(
        penguin_id: int,
        _admin: AdminPrincipal = admin_dep,
    ) -> FriendListResponse:
        service = _require_friends(friends)
        rows = await service.list_presence(penguin_id)
        return FriendListResponse(
            penguin_id=penguin_id,
            friends=[
                FriendPresenceView(
                    friend_id=edge.friend_id,
                    status=edge.status,
                    online=presence.online,
                    place=presence.place,
                    world_id=presence.world_id,
                )
                for edge, presence in rows
            ],
        )

    @app.get(
        "/v1/penguins/{penguin_id}/friends/{friend_id}/jump-target",
        response_model=FriendJumpTargetResponse,
    )
    async def friend_jump_target(
        penguin_id: int,
        friend_id: int,
        _admin: AdminPrincipal = admin_dep,
    ) -> FriendJumpTargetResponse:
        service = _require_friends(friends)
        target = await service.jump_target(penguin_id, friend_id)
        if target is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="accepted friendship not found",
            )
        return FriendJumpTargetResponse(
            penguin_id=penguin_id,
            friend_id=target.friend_id,
            online=target.online,
            world_id=target.world_id,
            host=target.host,
            port=target.port,
            place=target.place,
            world_name=target.world_name,
        )

    return app


def _require_economy(economy: EconomyService | None) -> EconomyService:
    if economy is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="economy service not configured",
        )
    return economy


def _require_friends(friends: FriendService | None) -> FriendService:
    if friends is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="friends service not configured",
        )
    return friends


async def _publish_catalog_invalidate(
    channel: SyncChannel,
    *,
    catalog: ContentCatalogService | None,
    sync: SyncDispatcher | None,
) -> None:
    """Push SyncChannel invalidate via ContentCatalogService or SyncDispatcher."""
    if catalog is not None:
        await catalog.request_invalidate(channel)
        return
    if sync is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="catalog sync not configured",
        )
    if not sync.running:
        await sync.start()
    if sync.uses_events:
        await sync.publish_invalidate(channel.value)
    if sync.uses_db_listen:
        await sync.notify_db_change(channel.value)


__all__ = ["create_admin_app"]
