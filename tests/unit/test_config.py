"""Settings defaults for locked SYNC_MODE / CLIENT_MODE / DSN types."""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from timesio.enums import ClientMode, ModerationTimeoutPolicy, SyncMode
from timesio.infra.config import Settings


def test_defaults() -> None:
    settings = Settings()
    assert settings.sync_mode is SyncMode.DB_LISTEN
    assert settings.client_mode is ClientMode.CROSS
    assert settings.api_version == 153
    assert "postgresql+asyncpg://" in settings.postgres_dsn
    assert settings.redis_url.startswith("redis://")
    assert settings.admin_port == 8080
    assert settings.admin_auth_mode == "stub"
    assert settings.admin_username == "admin"
    assert settings.admin_password == "admin"
    assert settings.validated_postgres_dsn().startswith("postgresql+asyncpg://")
    assert settings.validated_redis_url().startswith("redis://")
    assert settings.chat_enabled is True
    assert settings.chat_moderation_timeout_policy is ModerationTimeoutPolicy.FAIL_OPEN
    assert settings.chat_llm_url is None
    assert settings.plugin_config_path is None
    assert settings.plugin_modules == ""
    assert settings.resolved_plugin_config().enabled_keys() == ()


def test_rejects_bad_dsn_schemes() -> None:
    with pytest.raises(ValidationError):
        Settings(postgres_dsn="postgresql://timesio@localhost/timesio")
    with pytest.raises(ValidationError):
        Settings(redis_url="http://localhost:6379/0")
