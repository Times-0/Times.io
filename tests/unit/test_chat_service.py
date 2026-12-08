"""ChatService pipeline: escape, gates, command fork, broadcast."""

from __future__ import annotations

from dataclasses import dataclass

import pytest

from timesio.domain.chat import ChatSayStatus, ChatService
from timesio.domain.player import PlayerRuntime
from timesio.domain.room import RoomDefinition, RoomService
from timesio.domain.session import memory_session
from timesio.enums import Capability, ChatDropReason, ChatFilterDecision, ModeratorLevel
from timesio.moderation import (
    ChatModerationResult,
    ChatModerationService,
    MemoryChatRateLimiter,
    RulesChatModerator,
)


def _rooms() -> RoomService:
    svc = RoomService()
    svc.register(RoomDefinition(internal_id=1, ext_id=100, name="town", max_users=20))
    return svc


def _player(pid: int, **kwargs: object) -> PlayerRuntime:
    return PlayerRuntime(penguin_id=pid, nickname=f"p{pid}", **kwargs)  # type: ignore[arg-type]


@pytest.mark.asyncio
async def test_escape_and_room_broadcast() -> None:
    rooms = _rooms()
    chat = ChatService(
        rooms=rooms,
        rate_limiter=MemoryChatRateLimiter(max_messages=20, window_seconds=60),
    )
    a = memory_session("a", _player(1))
    b = memory_session("b", _player(2, capability=Capability.AS2))
    await rooms.join(a, 100)
    await rooms.join(b, 100)
    a.outbound.clear()
    b.outbound.clear()

    result = await chat.say(a, 1, " hi|there ")
    assert result.status is ChatSayStatus.BROADCAST
    assert result.message == r"hi\|there"
    wire = r"%xt%sm%1%1%hi\|there%"
    assert wire in a.outbound
    assert wire in b.outbound


@pytest.mark.asyncio
async def test_sender_mismatch_and_not_in_room() -> None:
    rooms = _rooms()
    chat = ChatService(rooms=rooms, rate_limiter=None)
    session = memory_session("s", _player(1))
    mismatch = await chat.say(session, 99, "hi")
    assert mismatch.reason is ChatDropReason.SENDER_MISMATCH

    missing = await chat.say(session, 1, "hi")
    assert missing.reason is ChatDropReason.NOT_IN_ROOM


@pytest.mark.asyncio
async def test_command_fork_never_broadcasts() -> None:
    rooms = _rooms()
    chat = ChatService(rooms=rooms, rate_limiter=None)
    session = memory_session("s", _player(1))
    other = memory_session("o", _player(2))
    await rooms.join(session, 100)
    await rooms.join(other, 100)
    session.outbound.clear()
    other.outbound.clear()

    result = await chat.say(session, 1, "!jr 110")
    assert result.status is ChatSayStatus.COMMAND
    assert result.reason is ChatDropReason.COMMAND
    # Private speaker feedback is allowed; never room-broadcast as public chat.
    assert not any("%xt%sm%" in p for p in other.outbound)


@pytest.mark.asyncio
async def test_mute_stealth_mascot_gates() -> None:
    rooms = _rooms()
    chat = ChatService(rooms=rooms, rate_limiter=None)

    muted = memory_session("m", _player(1, muted=True))
    await rooms.join(muted, 100)
    assert (await chat.say(muted, 1, "hi")).reason is ChatDropReason.MUTED

    stealth = memory_session("st", _player(2, moderator=ModeratorLevel.STEALTH))
    await rooms.join(stealth, 100)
    assert (await chat.say(stealth, 2, "hi")).reason is ChatDropReason.STEALTH

    mascot = memory_session("ma", _player(3, moderator=ModeratorLevel.MASCOT))
    await rooms.join(mascot, 100)
    assert (await chat.say(mascot, 3, "hi")).reason is ChatDropReason.MASCOT


@dataclass(slots=True)
class _MuteLlm:
    async def score(self, text: str) -> ChatModerationResult:
        del text
        return ChatModerationResult(
            decision=ChatFilterDecision.MUTE,
            score=70.0,
            source="llm",
        )


@dataclass(slots=True)
class _KickLlm:
    async def score(self, text: str) -> ChatModerationResult:
        del text
        return ChatModerationResult(
            decision=ChatFilterDecision.KICK,
            score=85.0,
            source="llm",
        )


@pytest.mark.asyncio
async def test_moderation_mute_enforcement() -> None:
    rooms = _rooms()
    chat = ChatService(
        rooms=rooms,
        moderation=ChatModerationService(llm=_MuteLlm()),
        rate_limiter=None,
    )
    session = memory_session("s", _player(1))
    await rooms.join(session, 100)
    result = await chat.say(session, 1, "toxic")
    assert result.status is ChatSayStatus.ENFORCED
    assert session.player is not None
    assert session.player.muted is True


@pytest.mark.asyncio
async def test_moderation_kick_disconnects() -> None:
    rooms = _rooms()
    chat = ChatService(
        rooms=rooms,
        moderation=ChatModerationService(llm=_KickLlm()),
        rate_limiter=None,
    )
    session = memory_session("s", _player(1))
    await rooms.join(session, 100)
    result = await chat.say(session, 1, "toxic")
    assert result.status is ChatSayStatus.ENFORCED
    assert session.closed is True
    assert rooms.room_of(1) is None


@pytest.mark.asyncio
async def test_rules_block_without_broadcast() -> None:
    rooms = _rooms()
    chat = ChatService(
        rooms=rooms,
        moderation=ChatModerationService(
            rules=RulesChatModerator(blocked_terms=frozenset({"blocked"}))
        ),
        rate_limiter=None,
    )
    a = memory_session("a", _player(1))
    b = memory_session("b", _player(2))
    await rooms.join(a, 100)
    await rooms.join(b, 100)
    a.outbound.clear()
    b.outbound.clear()
    result = await chat.say(a, 1, "blocked")
    assert result.status is ChatSayStatus.DROPPED
    assert result.reason is ChatDropReason.BLOCKED
    assert not any("%xt%sm%" in p for p in a.outbound + b.outbound)


@pytest.mark.asyncio
async def test_rate_limit_drops() -> None:
    rooms = _rooms()
    chat = ChatService(
        rooms=rooms,
        rate_limiter=MemoryChatRateLimiter(max_messages=1, window_seconds=60),
    )
    session = memory_session("s", _player(1))
    await rooms.join(session, 100)
    assert (await chat.say(session, 1, "one")).status is ChatSayStatus.BROADCAST
    assert (await chat.say(session, 1, "two")).reason is ChatDropReason.RATE_LIMITED


@pytest.mark.asyncio
async def test_disabled_chat() -> None:
    rooms = _rooms()
    chat = ChatService(rooms=rooms, enabled=False, rate_limiter=None)
    session = memory_session("s", _player(1))
    await rooms.join(session, 100)
    assert (await chat.say(session, 1, "hi")).reason is ChatDropReason.DISABLED
