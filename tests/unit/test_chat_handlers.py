"""Typed ``m#sm`` handlers + world router mount."""

from __future__ import annotations

import pytest

from timesio.domain.chat_factory import build_chat_service
from timesio.domain.player import PlayerRuntime
from timesio.domain.session import memory_session
from timesio.domain.world import WorldEngine
from timesio.enums import (
    ConnectionPhase,
    MessageAction,
    ModerationTimeoutPolicy,
    XtCategory,
    xt_action_key,
)
from timesio.infra.config import Settings
from timesio.moderation import MemoryChatRateLimiter
from timesio.protocol.codec import decode_packet
from timesio.protocol.handlers import SendMessageBody, build_world_router, message_router
from timesio.protocol.router import HandlerDeps, body_from_packet


def test_message_action_key_and_body() -> None:
    assert xt_action_key(XtCategory.MESSAGE, MessageAction.SEND_MESSAGE) == "m#sm"
    assert message_router.resolve_action(MessageAction.SEND_MESSAGE) == "m#sm"
    pkt = decode_packet("%xt%m%sm%1%7%hello%")
    body = body_from_packet(SendMessageBody, pkt)
    assert isinstance(body, SendMessageBody)
    assert body.penguin_id == 7
    assert body.text == "hello"


@pytest.mark.asyncio
async def test_send_message_handler_broadcasts() -> None:
    engine = WorldEngine(world_id="1", capacity=50)
    assert engine.chat is not None
    engine.chat.rate_limiter = MemoryChatRateLimiter(max_messages=20, window_seconds=60)

    speaker = memory_session("a", PlayerRuntime(penguin_id=1, nickname="one"))
    listener = memory_session("b", PlayerRuntime(penguin_id=2, nickname="two"))
    await engine.attach_session(speaker, speaker.player)  # type: ignore[arg-type]
    await engine.attach_session(listener, listener.player)  # type: ignore[arg-type]
    await engine.rooms.join(speaker, 100)
    await engine.rooms.join(listener, 100)
    speaker.phase = ConnectionPhase.WORLD
    speaker.outbound.clear()
    listener.outbound.clear()

    router = build_world_router()
    deps = HandlerDeps().bind(speaker, engine)
    ok = await router.dispatch(
        ConnectionPhase.WORLD,
        decode_packet("%xt%m%sm%1%1%hello world%"),
        deps,
        session=speaker,
    )
    assert ok is True
    wire = "%xt%sm%1%1%hello world%"
    assert wire in speaker.outbound
    assert wire in listener.outbound


@pytest.mark.asyncio
async def test_build_chat_service_from_settings() -> None:
    settings = Settings(
        chat_llm_url=None,
        chat_moderation_timeout_policy=ModerationTimeoutPolicy.FAIL_OPEN,
        chat_max_length=32,
        chat_rate_limit_max=3,
    )
    engine = WorldEngine(world_id="1", capacity=10)
    chat = build_chat_service(settings, engine.rooms)
    assert chat.enabled is True
    assert chat.moderation.rules.max_length == 32
    assert chat.moderation.timeout_policy is ModerationTimeoutPolicy.FAIL_OPEN
