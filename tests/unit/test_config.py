"""Settings defaults for locked SYNC_MODE / CLIENT_MODE."""

from __future__ import annotations

from timesio.enums import ClientMode, SyncMode
from timesio.infra.config import Settings


def test_defaults() -> None:
    settings = Settings()
    assert settings.sync_mode is SyncMode.DB_LISTEN
    assert settings.client_mode is ClientMode.CROSS
    assert settings.api_version == 153
    assert "postgresql+asyncpg://" in settings.postgres_dsn
    assert settings.redis_url.startswith("redis://")
