"""Minimal FastAPI admin surface for health + penguin lookup stubs."""

from __future__ import annotations

from typing import Any

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, ConfigDict
from sqlalchemy import select
from sqlalchemy.orm import selectinload

from timesio.enums import ModeratorLevel
from timesio.infra.config import Settings
from timesio.infra.postgres import FakePostgres, PostgresPort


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


def create_admin_app(
    settings: Settings,
    postgres: PostgresPort | None = None,
) -> FastAPI:
    """Build the admin ASGI app. Uses FakePostgres when none provided (tests)."""
    db: PostgresPort | FakePostgres = postgres if postgres is not None else FakePostgres()
    app = FastAPI(title="Times.io Admin", version="0.1.0")

    @app.get("/health", response_model=HealthResponse)
    async def health() -> HealthResponse:
        return HealthResponse(world_id=settings.world_id)

    @app.get("/v1/penguins/{penguin_id}", response_model=PenguinAdminView)
    async def get_penguin(penguin_id: int) -> PenguinAdminView:
        async with db.session() as session:
            if session is None:
                # FakePostgres yields None — stub not-found until SoR wired.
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

    return app
