"""Chat channel: validate → escape → command fork → gates → moderate → broadcast."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import StrEnum

from timesio.domain.room import RoomService
from timesio.domain.session import Session
from timesio.enums import ChatDropReason, ChatFilterDecision
from timesio.moderation import (
    ChatModerationResult,
    ChatModerationService,
    ChatRateLimiter,
    MemoryChatRateLimiter,
)
from timesio.protocol.packets import SendMessagePacket


class ChatSayStatus(StrEnum):
    """Terminal status for one ``say`` attempt."""

    BROADCAST = "broadcast"
    DROPPED = "dropped"
    COMMAND = "command"
    ENFORCED = "enforced"


@dataclass(slots=True, frozen=True)
class ChatSayResult:
    status: ChatSayStatus
    reason: ChatDropReason | None = None
    message: str | None = None
    packet: SendMessagePacket | None = None
    moderation: ChatModerationResult | None = None
    delivered: tuple[Session, ...] = ()


@dataclass
class ChatService:
    """In-room chat with rules + LLM moderation (timeout fail-open by default)."""

    rooms: RoomService
    moderation: ChatModerationService = field(default_factory=ChatModerationService)
    rate_limiter: ChatRateLimiter | None = field(default_factory=MemoryChatRateLimiter)
    enabled: bool = True
    command_prefix: str = "!"

    def bind_rooms(self, rooms: RoomService) -> None:
        """Re-bind after ``WorldEngine.hydrate_places(replace=True)``."""
        self.rooms = rooms

    @staticmethod
    def escape_message(text: str) -> str:
        """Trim and escape pipe delimiters for XT payloads (``|`` → ``\\|``)."""
        return text.strip().replace("|", r"\|")

    async def say(
        self,
        session: Session,
        penguin_id: int,
        text: str,
    ) -> ChatSayResult:
        if not self.enabled:
            return ChatSayResult(status=ChatSayStatus.DROPPED, reason=ChatDropReason.DISABLED)

        player = session.player
        if player is None:
            return ChatSayResult(
                status=ChatSayStatus.DROPPED,
                reason=ChatDropReason.NOT_IN_ROOM,
            )
        if penguin_id != player.penguin_id:
            return ChatSayResult(
                status=ChatSayStatus.DROPPED,
                reason=ChatDropReason.SENDER_MISMATCH,
            )

        room = self.rooms.room_of(player.penguin_id)
        if room is None:
            return ChatSayResult(
                status=ChatSayStatus.DROPPED,
                reason=ChatDropReason.NOT_IN_ROOM,
            )

        escaped = self.escape_message(text)
        if not escaped:
            return ChatSayResult(status=ChatSayStatus.DROPPED, reason=ChatDropReason.EMPTY)

        if escaped.startswith(self.command_prefix):
            await self._handle_command(session, escaped)
            return ChatSayResult(
                status=ChatSayStatus.COMMAND,
                reason=ChatDropReason.COMMAND,
                message=escaped,
            )

        if player.muted:
            return ChatSayResult(status=ChatSayStatus.DROPPED, reason=ChatDropReason.MUTED)
        if player.stealth:
            return ChatSayResult(status=ChatSayStatus.DROPPED, reason=ChatDropReason.STEALTH)
        if player.mascot:
            return ChatSayResult(status=ChatSayStatus.DROPPED, reason=ChatDropReason.MASCOT)

        if self.rate_limiter is not None and not await self.rate_limiter.allow(player.penguin_id):
            return ChatSayResult(
                status=ChatSayStatus.DROPPED,
                reason=ChatDropReason.RATE_LIMITED,
            )

        moderation = await self.moderation.moderate(escaped)
        if moderation.decision is not ChatFilterDecision.ALLOW:
            await self._apply_enforcement(session, moderation.decision)
            return ChatSayResult(
                status=ChatSayStatus.ENFORCED
                if moderation.decision
                in {
                    ChatFilterDecision.MUTE,
                    ChatFilterDecision.KICK,
                    ChatFilterDecision.BAN,
                }
                else ChatSayStatus.DROPPED,
                reason=ChatDropReason.ENFORCEMENT
                if moderation.decision
                in {
                    ChatFilterDecision.MUTE,
                    ChatFilterDecision.KICK,
                    ChatFilterDecision.BAN,
                }
                else ChatDropReason.BLOCKED,
                message=escaped,
                moderation=moderation,
            )

        packet = SendMessagePacket(
            room_id=room.internal_id,
            penguin_id=player.penguin_id,
            message=escaped,
        )
        delivered = await self.rooms.broadcast(room, packet)
        return ChatSayResult(
            status=ChatSayStatus.BROADCAST,
            message=escaped,
            packet=packet,
            moderation=moderation,
            delivered=tuple(delivered),
        )

    async def _handle_command(self, session: Session, text: str) -> None:
        """Command channel fork — ``!…`` never becomes ``sm``. Stub registry for now."""
        del session, text

    async def _apply_enforcement(
        self,
        session: Session,
        decision: ChatFilterDecision,
    ) -> None:
        player = session.player
        if player is None:
            return
        if decision is ChatFilterDecision.MUTE:
            player.muted = True
            return
        if decision in {ChatFilterDecision.KICK, ChatFilterDecision.BAN}:
            # Durable ban tables stay out of this slice; kick/ban drop the live session.
            await self.rooms.disconnect(session)
            return
