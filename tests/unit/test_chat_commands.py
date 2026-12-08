"""Chat ``!`` command registry + ChatService fork."""

from __future__ import annotations

import pytest

from timesio.domain.chat import ChatSayStatus, ChatService
from timesio.domain.commands import (
    ChatCommandContext,
    ChatCommandRegistry,
    ChatCommandResult,
    build_default_commands,
)
from timesio.domain.economy import EconomyService, MemoryEconomyStore
from timesio.domain.player import PlayerRuntime
from timesio.domain.room import RoomDefinition, RoomService
from timesio.domain.session import memory_session
from timesio.enums import (
    ChatCommandName,
    ChatCommandStatus,
    ChatDropReason,
    CoinLedgerReason,
)


def _rooms() -> RoomService:
    svc = RoomService()
    svc.register(RoomDefinition(internal_id=1, ext_id=100, name="town", max_users=20))
    return svc


def _player(pid: int, **kwargs: object) -> PlayerRuntime:
    return PlayerRuntime(penguin_id=pid, nickname=f"p{pid}", **kwargs)  # type: ignore[arg-type]


@pytest.mark.asyncio
async def test_builtin_commands_help_id_ping() -> None:
    rooms = _rooms()
    economy = EconomyService(store=MemoryEconomyStore())
    chat = ChatService(rooms=rooms, economy=economy, rate_limiter=None)
    session = memory_session("s", _player(1))
    other = memory_session("o", _player(2))
    await rooms.join(session, 100)
    await rooms.join(other, 100)
    session.outbound.clear()
    other.outbound.clear()

    help_result = await chat.say(session, 1, "!help")
    assert help_result.status is ChatSayStatus.COMMAND
    assert help_result.command is not None
    assert help_result.command.status is ChatCommandStatus.OK
    assert help_result.command.reply is not None
    assert "!ping" in help_result.command.reply
    assert any("%xt%sm%1%1%commands:" in p for p in session.outbound)
    assert not any("%xt%sm%" in p for p in other.outbound)

    session.outbound.clear()
    id_result = await chat.say(session, 1, "!id")
    assert id_result.command is not None
    assert id_result.command.reply == "id 1"

    session.outbound.clear()
    ping = await chat.say(session, 1, "!ping")
    assert ping.command is not None
    assert ping.command.reply == "pong"


@pytest.mark.asyncio
async def test_coins_command_pushes_gtc() -> None:
    rooms = _rooms()
    economy = EconomyService(store=MemoryEconomyStore())
    await economy.credit(1, 33, reason=CoinLedgerReason.STARTER_GRANT, push=False)
    chat = ChatService(rooms=rooms, economy=economy, rate_limiter=None)
    session = memory_session("s", _player(1))
    await rooms.join(session, 100)
    economy.bind_sessions({1: session})
    session.outbound.clear()

    result = await chat.say(session, 1, "!coins")
    assert result.command is not None
    assert result.command.status is ChatCommandStatus.OK
    assert "%xt%gtc%1%33%" in session.outbound


@pytest.mark.asyncio
async def test_unknown_command_escape_hatch_fallback() -> None:
    rooms = _rooms()
    registry = ChatCommandRegistry(rooms=rooms)

    @registry.on("echo")
    async def echo(ctx: ChatCommandContext) -> ChatCommandResult:
        return ChatCommandResult(
            status=ChatCommandStatus.OK,
            name="echo",
            reply=" ".join(ctx.args),
        )

    async def fallback(ctx: ChatCommandContext) -> ChatCommandResult:
        return ChatCommandResult(
            status=ChatCommandStatus.UNKNOWN,
            name=ctx.name,
            reply=f"nope:{ctx.name}",
        )

    registry.set_fallback(fallback)
    chat = ChatService(rooms=rooms, commands=registry, rate_limiter=None)
    session = memory_session("s", _player(1))
    await rooms.join(session, 100)

    echo_result = await chat.say(session, 1, "!echo hi there")
    assert echo_result.command is not None
    assert echo_result.command.reply == "hi there"

    unknown = await chat.say(session, 1, "!wat")
    assert unknown.reason is ChatDropReason.COMMAND
    assert unknown.command is not None
    assert unknown.command.reply == "nope:wat"


@pytest.mark.asyncio
async def test_command_never_room_broadcasts() -> None:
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
    assert not any("%xt%sm%" in p for p in other.outbound)


def test_default_registry_names() -> None:
    registry = build_default_commands()
    assert ChatCommandName.HELP.value in registry.names()
    assert ChatCommandName.COINS.value in registry.names()
    assert registry.normalize_name(ChatCommandName.PING) == "ping"
    assert registry.normalize_name("!ID") == "id"
