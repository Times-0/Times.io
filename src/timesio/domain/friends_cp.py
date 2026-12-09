"""Friends-cp social-plane stubs (deferred product; typed ports + memory).

Friends-cp itself is a client SWF / play-page companion (Disney friends list UI),
not a discrete XT opcode family. Classic buddy XT (``b#gb`` / ``b#bf`` / ``b#br`` /
``b#ba`` / ``b#rb``) already lands on :class:`~timesio.domain.friends.FriendService`.
This module defines the **side-channel social plane** the Disney UI would consume
(presence cards, best-friend pins, character buddies) without copying GPL Friends-cp
or wiring live Firebase.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Protocol

from pydantic import BaseModel, ConfigDict, Field

from timesio.domain.friends import BuddyListEntry, FriendService
from timesio.enums import FriendsCpEventKind, FriendsCpPresenceState, FriendshipStatus
from timesio.errors import DomainError


class FriendsCpError(DomainError):
    """Friends-cp social-plane domain failure."""


class FriendsCpPresenceSnapshot(BaseModel):
    """Side-channel presence card projected for the Friends-cp UI."""

    model_config = ConfigDict(frozen=True)

    penguin_id: int = Field(ge=1)
    state: FriendsCpPresenceState = FriendsCpPresenceState.OFFLINE
    world_id: str | None = None
    place: str | None = None
    nickname: str | None = None


class FriendsCpRosterEntry(BaseModel):
    """One roster row for the Disney-style friends list projection."""

    model_config = ConfigDict(frozen=True)

    friend_id: int = Field(ge=1)
    nickname: str
    online: bool = False
    best_friend: bool = False
    world_id: str | None = None
    place: str | None = None
    character_id: int | None = Field(default=None, ge=1)


class FriendsCpEvent(BaseModel):
    """Outbound social-plane event (tests / future JumpLine fan-out)."""

    model_config = ConfigDict(frozen=True)

    kind: FriendsCpEventKind
    penguin_id: int = Field(ge=1)
    friend_id: int | None = Field(default=None, ge=1)
    presence: FriendsCpPresenceSnapshot | None = None


class FriendsCpPlane(Protocol):
    """Port for the deferred Friends-cp social plane (no live transport)."""

    async def publish_presence(self, snapshot: FriendsCpPresenceSnapshot) -> None: ...

    async def clear_presence(self, penguin_id: int) -> None: ...

    async def get_presence(self, penguin_id: int) -> FriendsCpPresenceSnapshot | None: ...

    async def set_best_friend(
        self,
        penguin_id: int,
        friend_id: int,
        *,
        pinned: bool,
    ) -> None: ...

    async def list_best_friends(self, penguin_id: int) -> frozenset[int]: ...

    async def add_character_buddy(self, penguin_id: int, character_id: int) -> None: ...

    async def list_character_buddies(self, penguin_id: int) -> frozenset[int]: ...

    async def drain_events(self) -> list[FriendsCpEvent]: ...


@dataclass
class MemoryFriendsCpPlane:
    """Process-local Friends-cp plane for unit tests and deferred scaffolding."""

    presence: dict[int, FriendsCpPresenceSnapshot] = field(default_factory=dict)
    best_friends: dict[int, set[int]] = field(default_factory=dict)
    character_buddies: dict[int, set[int]] = field(default_factory=dict)
    events: list[FriendsCpEvent] = field(default_factory=list)

    async def publish_presence(self, snapshot: FriendsCpPresenceSnapshot) -> None:
        self.presence[snapshot.penguin_id] = snapshot
        self.events.append(
            FriendsCpEvent(
                kind=FriendsCpEventKind.PRESENCE_CHANGED,
                penguin_id=snapshot.penguin_id,
                presence=snapshot,
            )
        )

    async def clear_presence(self, penguin_id: int) -> None:
        offline = FriendsCpPresenceSnapshot(
            penguin_id=penguin_id,
            state=FriendsCpPresenceState.OFFLINE,
        )
        self.presence[penguin_id] = offline
        self.events.append(
            FriendsCpEvent(
                kind=FriendsCpEventKind.PRESENCE_CHANGED,
                penguin_id=penguin_id,
                presence=offline,
            )
        )

    async def get_presence(self, penguin_id: int) -> FriendsCpPresenceSnapshot | None:
        return self.presence.get(penguin_id)

    async def set_best_friend(
        self,
        penguin_id: int,
        friend_id: int,
        *,
        pinned: bool,
    ) -> None:
        if penguin_id == friend_id:
            raise FriendsCpError("cannot pin self as best friend")
        pins = self.best_friends.setdefault(penguin_id, set())
        if pinned:
            pins.add(friend_id)
        else:
            pins.discard(friend_id)
        self.events.append(
            FriendsCpEvent(
                kind=FriendsCpEventKind.BEST_FRIEND_CHANGED,
                penguin_id=penguin_id,
                friend_id=friend_id,
            )
        )

    async def list_best_friends(self, penguin_id: int) -> frozenset[int]:
        return frozenset(self.best_friends.get(penguin_id, ()))

    async def add_character_buddy(self, penguin_id: int, character_id: int) -> None:
        if character_id < 1:
            raise FriendsCpError("invalid character id")
        self.character_buddies.setdefault(penguin_id, set()).add(character_id)
        self.events.append(
            FriendsCpEvent(
                kind=FriendsCpEventKind.CHARACTER_BUDDY_ADDED,
                penguin_id=penguin_id,
                friend_id=character_id,
            )
        )

    async def list_character_buddies(self, penguin_id: int) -> frozenset[int]:
        return frozenset(self.character_buddies.get(penguin_id, ()))

    async def drain_events(self) -> list[FriendsCpEvent]:
        drained = list(self.events)
        self.events.clear()
        return drained


@dataclass
class FriendsCpBridge:
    """Projects :class:`FriendService` + Redis presence into the Friends-cp plane.

    XT handlers keep talking to ``FriendService``; this bridge is the hook point
    when a Disney friends client (or tests) needs the social-plane view.
    """

    friends: FriendService
    plane: FriendsCpPlane = field(default_factory=MemoryFriendsCpPlane)

    async def sync_online(self, penguin_id: int) -> FriendsCpPresenceSnapshot:
        """Publish an online card from Redis presence (via FriendService)."""
        presence = await self.friends.presence_of(penguin_id)
        nickname = await self.friends.resolve_nickname(penguin_id)
        state = FriendsCpPresenceState.ONLINE if presence.online else FriendsCpPresenceState.OFFLINE
        snapshot = FriendsCpPresenceSnapshot(
            penguin_id=penguin_id,
            state=state,
            world_id=presence.world_id,
            place=presence.place,
            nickname=nickname,
        )
        await self.plane.publish_presence(snapshot)
        return snapshot

    async def sync_offline(self, penguin_id: int) -> None:
        await self.plane.clear_presence(penguin_id)

    async def roster(self, penguin_id: int) -> list[FriendsCpRosterEntry]:
        """Accepted friends + best-friend pins + presence for the social plane."""
        pins = await self.plane.list_best_friends(penguin_id)
        entries: list[FriendsCpRosterEntry] = []
        for edge, presence in await self.friends.list_presence(
            penguin_id,
            status=FriendshipStatus.ACCEPTED,
        ):
            nickname = await self.friends.resolve_nickname(edge.friend_id)
            if nickname is None or not nickname:
                nickname = str(edge.friend_id)
            entries.append(
                FriendsCpRosterEntry(
                    friend_id=edge.friend_id,
                    nickname=nickname,
                    online=presence.online,
                    best_friend=edge.friend_id in pins,
                    world_id=presence.world_id,
                    place=presence.place,
                )
            )
        # Stable: best friends first, then online, then friend_id.
        entries.sort(
            key=lambda row: (
                not row.best_friend,
                not row.online,
                row.friend_id,
            )
        )
        return entries

    async def roster_from_buddy_entries(
        self,
        penguin_id: int,
        entries: list[BuddyListEntry],
    ) -> list[FriendsCpRosterEntry]:
        """Map classic ``b#gb`` rows into Friends-cp roster DTOs (XT hook helper)."""
        pins = await self.plane.list_best_friends(penguin_id)
        rows = [
            FriendsCpRosterEntry(
                friend_id=entry.friend_id,
                nickname=entry.nickname,
                online=entry.online,
                best_friend=entry.friend_id in pins,
            )
            for entry in entries
        ]
        rows.sort(
            key=lambda row: (
                not row.best_friend,
                not row.online,
                row.friend_id,
            )
        )
        return rows


__all__ = [
    "FriendsCpBridge",
    "FriendsCpError",
    "FriendsCpEvent",
    "FriendsCpPlane",
    "FriendsCpPresenceSnapshot",
    "FriendsCpRosterEntry",
    "MemoryFriendsCpPlane",
]
