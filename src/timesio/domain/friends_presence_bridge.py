"""Friends-cp + Firebase presence bridge façade over FriendService.

Single entry point for deferred social-plane / Firebase mirrors. XT buddy
handlers stay on :class:`~timesio.domain.friends.FriendService`; call this
bridge when projecting Redis presence into Friends-cp cards or the local
Firebase presence stub (JumpLine / Disney UI later).
"""

from __future__ import annotations

from dataclasses import dataclass, field

from timesio.domain.firebase_bridge import (
    FirebasePresencePort,
    FirebasePresenceRecord,
    MemoryFirebasePresence,
    stub_uid_for_penguin,
)
from timesio.domain.friends import BuddyListEntry, FriendService
from timesio.domain.friends_cp import (
    FriendsCpBridge,
    FriendsCpPlane,
    FriendsCpPresenceSnapshot,
    FriendsCpRosterEntry,
    MemoryFriendsCpPlane,
)


@dataclass
class FriendsPresenceBridge:
    """Compose FriendService → Friends-cp plane + Firebase presence stub."""

    friends: FriendService
    plane: FriendsCpPlane = field(default_factory=MemoryFriendsCpPlane)
    firebase: FirebasePresencePort = field(default_factory=MemoryFirebasePresence)
    _social: FriendsCpBridge | None = field(default=None, init=False, repr=False)

    def __post_init__(self) -> None:
        self.bind_friends(self.friends)

    def bind_friends(self, friends: FriendService) -> None:
        """Rebind the FriendService façade (WorldEngine wiring / tests)."""
        self.friends = friends
        self._social = FriendsCpBridge(friends=friends, plane=self.plane)

    @property
    def social(self) -> FriendsCpBridge:
        assert self._social is not None
        return self._social

    async def publish_online(self, penguin_id: int) -> FriendsCpPresenceSnapshot:
        """Sync Redis presence → Friends-cp card + Firebase stub row."""
        snapshot = await self.social.sync_online(penguin_id)
        uid = stub_uid_for_penguin(penguin_id)
        await self.firebase.set_connected(
            uid,
            penguin_id,
            world_id=snapshot.world_id,
            place=snapshot.place,
        )
        return snapshot

    async def publish_offline(self, penguin_id: int) -> FirebasePresenceRecord | None:
        """Clear Friends-cp + Firebase stub presence for ``penguin_id``."""
        await self.social.sync_offline(penguin_id)
        uid = stub_uid_for_penguin(penguin_id)
        return await self.firebase.set_disconnected(uid)

    async def roster(self, penguin_id: int) -> list[FriendsCpRosterEntry]:
        return await self.social.roster(penguin_id)

    async def roster_from_buddy_xt(
        self,
        penguin_id: int,
        entries: list[BuddyListEntry],
    ) -> list[FriendsCpRosterEntry]:
        """XT hook: map ``b#gb`` buddy rows into Friends-cp roster DTOs."""
        return await self.social.roster_from_buddy_entries(penguin_id, entries)

    async def firebase_presence(
        self,
        penguin_id: int,
    ) -> FirebasePresenceRecord | None:
        return await self.firebase.get_by_penguin(penguin_id)


__all__ = [
    "FriendsPresenceBridge",
]
