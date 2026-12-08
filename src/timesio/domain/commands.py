"""Chat ``!`` command registry — typed names, decorator register, raw escape hatch."""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field

from timesio.domain.economy import EconomyService
from timesio.domain.room import RoomService
from timesio.domain.session import Session
from timesio.enums import ChatCommandName, ChatCommandStatus
from timesio.protocol.packets import GetCoinsPacket, SendMessagePacket

ChatCommandHandler = Callable[["ChatCommandContext"], Awaitable["ChatCommandResult"]]


@dataclass(frozen=True, slots=True)
class ChatCommandContext:
    """One parsed ``!`` invocation."""

    session: Session
    raw_text: str
    name: str
    args: tuple[str, ...]
    rooms: RoomService | None = None
    economy: EconomyService | None = None


@dataclass(frozen=True, slots=True)
class ChatCommandResult:
    status: ChatCommandStatus
    name: str
    reply: str | None = None


@dataclass
class ChatCommandRegistry:
    """FastAPI-style command registry: ``@registry.on(ChatCommandName.HELP)``.

    Escape hatch: ``register("rawname", handler)`` / ``set_fallback`` for unknown
    commands — same clarity bar as packet routing.
    """

    prefix: str = "!"
    _handlers: dict[str, ChatCommandHandler] = field(default_factory=dict, repr=False)
    _fallback: ChatCommandHandler | None = field(default=None, repr=False)
    rooms: RoomService | None = None
    economy: EconomyService | None = None

    def names(self) -> tuple[str, ...]:
        return tuple(sorted(self._handlers))

    def normalize_name(self, name: str | ChatCommandName) -> str:
        text = name.value if isinstance(name, ChatCommandName) else name
        return text.strip().lower().lstrip(self.prefix)

    def register(
        self,
        name: str | ChatCommandName,
        handler: ChatCommandHandler,
    ) -> None:
        """Register by enum or raw string (escape hatch)."""
        self._handlers[self.normalize_name(name)] = handler

    def on(
        self,
        name: str | ChatCommandName,
    ) -> Callable[[ChatCommandHandler], ChatCommandHandler]:
        """Decorator: ``@registry.on(ChatCommandName.PING)``."""

        def decorator(fn: ChatCommandHandler) -> ChatCommandHandler:
            self.register(name, fn)
            return fn

        return decorator

    def set_fallback(self, handler: ChatCommandHandler | None) -> None:
        """Optional unknown-command escape hatch."""
        self._fallback = handler

    def is_command(self, text: str) -> bool:
        return text.startswith(self.prefix) and len(text) > len(self.prefix)

    def parse(self, text: str) -> tuple[str, tuple[str, ...]] | None:
        if not self.is_command(text):
            return None
        body = text[len(self.prefix) :].strip()
        if not body:
            return None
        parts = body.split()
        return parts[0].lower(), tuple(parts[1:])

    async def dispatch(self, session: Session, text: str) -> ChatCommandResult:
        parsed = self.parse(text)
        if parsed is None:
            return ChatCommandResult(
                status=ChatCommandStatus.UNKNOWN,
                name="",
                reply=None,
            )
        name, args = parsed
        ctx = ChatCommandContext(
            session=session,
            raw_text=text,
            name=name,
            args=args,
            rooms=self.rooms,
            economy=self.economy,
        )
        handler = self._handlers.get(name)
        if handler is None:
            if self._fallback is not None:
                return await self._fallback(ctx)
            return ChatCommandResult(
                status=ChatCommandStatus.UNKNOWN,
                name=name,
                reply=f"unknown command: {self.prefix}{name}",
            )
        return await handler(ctx)


def build_default_commands(
    *,
    rooms: RoomService | None = None,
    economy: EconomyService | None = None,
    prefix: str = "!",
) -> ChatCommandRegistry:
    """Ship a few clear built-ins: help / id / ping / coins."""
    registry = ChatCommandRegistry(prefix=prefix, rooms=rooms, economy=economy)

    @registry.on(ChatCommandName.HELP)
    async def help_command(ctx: ChatCommandContext) -> ChatCommandResult:
        listed = ", ".join(f"{registry.prefix}{n}" for n in registry.names())
        return ChatCommandResult(
            status=ChatCommandStatus.OK,
            name=ChatCommandName.HELP.value,
            reply=f"commands: {listed}",
        )

    @registry.on(ChatCommandName.ID)
    async def id_command(ctx: ChatCommandContext) -> ChatCommandResult:
        player = ctx.session.player
        if player is None:
            return ChatCommandResult(
                status=ChatCommandStatus.ERROR,
                name=ChatCommandName.ID.value,
                reply="no player",
            )
        return ChatCommandResult(
            status=ChatCommandStatus.OK,
            name=ChatCommandName.ID.value,
            reply=f"id {player.penguin_id}",
        )

    @registry.on(ChatCommandName.PING)
    async def ping_command(ctx: ChatCommandContext) -> ChatCommandResult:
        del ctx
        return ChatCommandResult(
            status=ChatCommandStatus.OK,
            name=ChatCommandName.PING.value,
            reply="pong",
        )

    @registry.on(ChatCommandName.COINS)
    async def coins_command(ctx: ChatCommandContext) -> ChatCommandResult:
        player = ctx.session.player
        if player is None:
            return ChatCommandResult(
                status=ChatCommandStatus.ERROR,
                name=ChatCommandName.COINS.value,
                reply="no player",
            )
        if ctx.economy is None:
            return ChatCommandResult(
                status=ChatCommandStatus.DENIED,
                name=ChatCommandName.COINS.value,
                reply="economy unavailable",
            )
        balance = await ctx.economy.balance(player.penguin_id)
        room_id = player.room_id if player.room_id is not None else -1
        await ctx.session.write(GetCoinsPacket(coins=balance, room_id=room_id))
        return ChatCommandResult(
            status=ChatCommandStatus.OK,
            name=ChatCommandName.COINS.value,
            reply=f"coins {balance}",
        )

    return registry


async def deliver_command_reply(
    session: Session,
    rooms: RoomService | None,
    result: ChatCommandResult,
) -> None:
    """Private speaker-only feedback (never room-broadcast as public ``sm``)."""
    if not result.reply:
        return
    player = session.player
    room_id = -1
    if player is not None and player.room_id is not None:
        room_id = player.room_id
    elif rooms is not None and player is not None:
        room = rooms.room_of(player.penguin_id)
        if room is not None:
            room_id = room.internal_id
    penguin_id = player.penguin_id if player is not None else 0
    await session.write(
        SendMessagePacket(
            room_id=room_id,
            penguin_id=penguin_id,
            message=result.reply,
        )
    )


__all__ = [
    "ChatCommandContext",
    "ChatCommandHandler",
    "ChatCommandRegistry",
    "ChatCommandResult",
    "build_default_commands",
    "deliver_command_reply",
]
