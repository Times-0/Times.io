"""Build ``ChatService`` from process settings (Pydantic boundary → domain)."""

from __future__ import annotations

from timesio.domain.chat import ChatService
from timesio.domain.economy import EconomyService
from timesio.domain.room import RoomService
from timesio.enums import ModerationTimeoutPolicy
from timesio.infra.config import Settings
from timesio.infra.rate_limit import build_rate_limiter, default_chat_policy
from timesio.infra.redis import RedisPort
from timesio.moderation import (
    ChatModerationService,
    HttpxLlmModerator,
    InfraChatRateLimiter,
    NullLlmModerator,
    RulesChatModerator,
)


def build_chat_service(
    settings: Settings,
    rooms: RoomService,
    *,
    redis: RedisPort | None = None,
    economy: EconomyService | None = None,
) -> ChatService:
    """Compose rules + optional httpx LLM + rate limiter from ``Settings``."""
    rules = RulesChatModerator(max_length=settings.chat_max_length)
    llm: HttpxLlmModerator | NullLlmModerator
    if settings.chat_llm_url:
        llm = HttpxLlmModerator(
            url=settings.chat_llm_url,
            timeout_seconds=settings.chat_llm_timeout_seconds,
        )
    else:
        llm = NullLlmModerator()

    moderation = ChatModerationService(
        rules=rules,
        llm=llm,
        timeout_seconds=settings.chat_llm_timeout_seconds,
        timeout_policy=ModerationTimeoutPolicy(settings.chat_moderation_timeout_policy),
    )

    # Chat fail-open: Redis errors allow send (see infra.rate_limit module doc).
    limiter = build_rate_limiter(
        default_chat_policy(
            limit=settings.chat_rate_limit_max,
            window_seconds=settings.chat_rate_limit_window_seconds,
            algorithm=settings.chat_rate_limit_algorithm,
            fail_policy=settings.chat_rate_limit_fail_policy,
        ),
        redis=redis,
    )

    return ChatService(
        rooms=rooms,
        moderation=moderation,
        rate_limiter=InfraChatRateLimiter(limiter=limiter),
        economy=economy,
        enabled=settings.chat_enabled,
    )
