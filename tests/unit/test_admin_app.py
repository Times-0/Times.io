"""Admin FastAPI health + penguin stub."""

from __future__ import annotations

import pytest
from httpx import ASGITransport, AsyncClient

from timesio.admin import create_admin_app
from timesio.infra.config import Settings


@pytest.mark.asyncio
async def test_admin_health() -> None:
    app = create_admin_app(Settings(world_id="42"))
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        resp = await client.get("/health")
    assert resp.status_code == 200
    assert resp.json() == {"status": "ok", "world_id": "42"}


@pytest.mark.asyncio
async def test_admin_penguin_not_found_on_fake_db() -> None:
    app = create_admin_app(Settings())
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        resp = await client.get("/v1/penguins/1")
    assert resp.status_code == 404
