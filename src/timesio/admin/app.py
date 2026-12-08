"""Minimal FastAPI admin surface for health + penguin lookup stubs."""

from __future__ import annotations

from typing import Any

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, ConfigDict

from timesio.infra.config import Settings
from timesio.infra.postgres import FakePostgres, PostgresPort


class HealthResponse(BaseModel):
    model_config = ConfigDict(frozen=True)

    status: str = "ok"
    world_id: str


class PenguinAdminView(BaseModel):
    """Admin boundary DTO — not a full profile dump."""

    model_config = ConfigDict(frozen=True)

    id: int
    username: str
    nickname: str
    coins_balance: int
    moderator: int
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
            from timesio.infra.models import Penguin

            row: Any = await session.get(Penguin, penguin_id)
            if row is None:
                raise HTTPException(status_code=404, detail="penguin not found")
            return PenguinAdminView(
                id=row.id,
                username=row.username,
                nickname=row.nickname,
                coins_balance=row.coins_balance,
                moderator=row.moderator,
                is_member=row.is_member,
            )

    return app
