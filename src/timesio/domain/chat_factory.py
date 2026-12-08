"""Build ``ChatService`` from process settings (Pydantic boundary → domain)."""

from __future__ import annotations

from timesio.domain.chat import ChatService
from timesio.domain.economy import EconomyService
from timesio.domain.room import RoomService
from timesio.enums import ModerationTimeoutPolicy
from timesio.infra.config import Settings
from timesio.infra.redis import RedisPort
from timesio.moderation import (
    ChatModerationService,
    HttpxLlmModerator,
    MemoryChatRateLimiter,
    NullLlmModerator,
    RedisChatRateLimiter,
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

    rate_limiter: RedisChatRateLimiter | MemoryChatRateLimiter
    if redis is not None:
        rate_limiter = RedisChatRateLimiter(
            redis=redis,
            max_messages=settings.chat_rate_limit_max,
            window_seconds=int(settings.chat_rate_limit_window_seconds),
        )
    else:
        rate_limiter = MemoryChatRateLimiter(
            max_messages=settings.chat_rate_limit_max,
            window_seconds=settings.chat_rate_limit_window_seconds,
        )

    return ChatService(
        rooms=rooms,
        moderation=moderation,
        rate_limiter=rate_limiter,
        economy=economy,
        enabled=settings.chat_enabled,
    )
