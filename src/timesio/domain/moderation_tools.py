"""Moderator kick/mute tools — domain side of ``o#k`` / ``o#m``."""

from __future__ import annotations

from collections.abc import Awaitable, Callable, Mapping
from dataclasses import dataclass, field

from timesio.domain.session import Session
from timesio.enums import ModerationAction, ModerationToolStatus, ModeratorLevel

DisconnectFn = Callable[[Session], Awaitable[None]]
SessionLookup = Callable[[int], Session | None]


def is_staff(level: ModeratorLevel) -> bool:
    """Staff gate for mod tools (moderator / stealth / mascot)."""
    return level is not ModeratorLevel.NONE


@dataclass(frozen=True, slots=True)
class ModerationToolResult:
    status: ModerationToolStatus
    action: ModerationAction
    actor_id: int | None = None
    target_id: int | None = None


@dataclass
class ModerationToolsService:
    """OOP façade for live kick / mute (enums, not magic strings)."""

    find_session: SessionLookup
    disconnect: DisconnectFn
    sessions: Mapping[int, Session] | None = None
    _actions: list[ModerationToolResult] = field(default_factory=list, repr=False)

    def bind(
        self,
        *,
        find_session: SessionLookup | None = None,
        disconnect: DisconnectFn | None = None,
        sessions: Mapping[int, Session] | None = None,
    ) -> None:
        if find_session is not None:
            self.find_session = find_session
        if disconnect is not None:
            self.disconnect = disconnect
        if sessions is not None:
            self.sessions = sessions

    def _lookup(self, penguin_id: int) -> Session | None:
        if self.sessions is not None:
            found = self.sessions.get(penguin_id)
            if found is not None:
                return found
        return self.find_session(penguin_id)

    def history(self) -> tuple[ModerationToolResult, ...]:
        return tuple(self._actions)

    async def kick(self, actor: Session, target_id: int) -> ModerationToolResult:
        return await self._apply(actor, target_id, action=ModerationAction.KICK)

    async def mute(self, actor: Session, target_id: int) -> ModerationToolResult:
        return await self._apply(actor, target_id, action=ModerationAction.MUTE)

    async def admin_kick(
        self,
        target_id: int,
        *,
        actor_id: int | None = None,
    ) -> ModerationToolResult:
        """Privileged Admin API kick — no live actor session required."""
        if target_id <= 0:
            result = ModerationToolResult(
                status=ModerationToolStatus.INVALID_TARGET,
                action=ModerationAction.KICK,
                actor_id=actor_id,
                target_id=target_id,
            )
            self._actions.append(result)
            return result

        target = self._lookup(target_id)
        if target is None or target.player is None or target.closed:
            result = ModerationToolResult(
                status=ModerationToolStatus.TARGET_MISSING,
                action=ModerationAction.KICK,
                actor_id=actor_id,
                target_id=target_id,
            )
            self._actions.append(result)
            return result

        await self.disconnect(target)
        result = ModerationToolResult(
            status=ModerationToolStatus.OK,
            action=ModerationAction.KICK,
            actor_id=actor_id,
            target_id=target_id,
        )
        self._actions.append(result)
        return result

    async def _apply(
        self,
        actor: Session,
        target_id: int,
        *,
        action: ModerationAction,
    ) -> ModerationToolResult:
        actor_player = actor.player
        if actor_player is None or not is_staff(actor_player.moderator):
            result = ModerationToolResult(
                status=ModerationToolStatus.DENIED,
                action=action,
                actor_id=actor_player.penguin_id if actor_player else None,
                target_id=target_id,
            )
            self._actions.append(result)
            return result

        if target_id <= 0:
            result = ModerationToolResult(
                status=ModerationToolStatus.INVALID_TARGET,
                action=action,
                actor_id=actor_player.penguin_id,
                target_id=target_id,
            )
            self._actions.append(result)
            return result

        target = self._lookup(target_id)
        if target is None or target.player is None or target.closed:
            result = ModerationToolResult(
                status=ModerationToolStatus.TARGET_MISSING,
                action=action,
                actor_id=actor_player.penguin_id,
                target_id=target_id,
            )
            self._actions.append(result)
            return result

        if action is ModerationAction.MUTE:
            target.player.muted = True
        elif action is ModerationAction.KICK:
            await self.disconnect(target)

        result = ModerationToolResult(
            status=ModerationToolStatus.OK,
            action=action,
            actor_id=actor_player.penguin_id,
            target_id=target_id,
        )
        self._actions.append(result)
        return result


__all__ = [
    "ModerationToolResult",
    "ModerationToolsService",
    "is_staff",
]
