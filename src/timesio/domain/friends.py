"""Friends presence spine: durable graph + Redis online / jump-target lookup.

Full Friends-cp social plane stays deferred; this module is the typed store +
presence query used by admin jump-target routes (and later XT friends handlers).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Protocol

from sqlalchemy import and_, delete, or_, select

from timesio.domain.presence import PresenceService
from timesio.domain.registry import WorldInstance, WorldRegistry
from timesio.enums import FriendshipStatus
from timesio.infra.models.friendship import Friendship
from timesio.infra.postgres import PostgresPort


@dataclass(frozen=True, slots=True)
class FriendshipEdge:
    """One directed durable friendship edge."""

    penguin_id: int
    friend_id: int
    status: FriendshipStatus


@dataclass(frozen=True, slots=True)
class FriendPresence:
    """Hot-plane presence snapshot for one friend."""

    friend_id: int
    online: bool
    place: str | None = None
    world_id: str | None = None


@dataclass(frozen=True, slots=True)
class FriendJumpTarget:
    """World host a client can jump to for an online friend."""

    friend_id: int
    online: bool
    world_id: str | None = None
    host: str | None = None
    port: int | None = None
    place: str | None = None
    world_name: str = ""


class FriendStore(Protocol):
    """Persistence port for the durable friend graph (Postgres SoR)."""

    async def list_edges(
        self,
        penguin_id: int,
        *,
        status: FriendshipStatus | None = FriendshipStatus.ACCEPTED,
    ) -> list[FriendshipEdge]: ...

    async def get_edge(self, penguin_id: int, friend_id: int) -> FriendshipEdge | None: ...

    async def upsert_edge(
        self,
        penguin_id: int,
        friend_id: int,
        status: FriendshipStatus,
    ) -> FriendshipEdge: ...

    async def remove_edge(self, penguin_id: int, friend_id: int) -> bool: ...

    async def remove_pair(self, penguin_id: int, friend_id: int) -> int: ...


@dataclass
class MemoryFriendStore:
    """Process-local friend graph for unit tests and early scaffolding."""

    edges: dict[tuple[int, int], FriendshipStatus] = field(default_factory=dict)

    async def list_edges(
        self,
        penguin_id: int,
        *,
        status: FriendshipStatus | None = FriendshipStatus.ACCEPTED,
    ) -> list[FriendshipEdge]:
        rows: list[FriendshipEdge] = []
        for (owner, friend_id), edge_status in sorted(self.edges.items()):
            if owner != penguin_id:
                continue
            if status is not None and edge_status is not status:
                continue
            rows.append(
                FriendshipEdge(
                    penguin_id=owner,
                    friend_id=friend_id,
                    status=edge_status,
                )
            )
        return rows

    async def get_edge(self, penguin_id: int, friend_id: int) -> FriendshipEdge | None:
        status = self.edges.get((penguin_id, friend_id))
        if status is None:
            return None
        return FriendshipEdge(penguin_id=penguin_id, friend_id=friend_id, status=status)

    async def upsert_edge(
        self,
        penguin_id: int,
        friend_id: int,
        status: FriendshipStatus,
    ) -> FriendshipEdge:
        if penguin_id == friend_id:
            raise ValueError("cannot friend self")
        self.edges[(penguin_id, friend_id)] = status
        return FriendshipEdge(penguin_id=penguin_id, friend_id=friend_id, status=status)

    async def remove_edge(self, penguin_id: int, friend_id: int) -> bool:
        return self.edges.pop((penguin_id, friend_id), None) is not None

    async def remove_pair(self, penguin_id: int, friend_id: int) -> int:
        removed = 0
        if await self.remove_edge(penguin_id, friend_id):
            removed += 1
        if await self.remove_edge(friend_id, penguin_id):
            removed += 1
        return removed


@dataclass
class PostgresFriendStore:
    """Postgres-backed ``friendships`` graph (SoR)."""

    postgres: PostgresPort

    @staticmethod
    def _to_edge(row: Friendship) -> FriendshipEdge:
        return FriendshipEdge(
            penguin_id=int(row.penguin_id),
            friend_id=int(row.friend_id),
            status=FriendshipStatus(row.status_code),
        )

    async def list_edges(
        self,
        penguin_id: int,
        *,
        status: FriendshipStatus | None = FriendshipStatus.ACCEPTED,
    ) -> list[FriendshipEdge]:
        clauses = [Friendship.penguin_id == penguin_id]
        if status is not None:
            clauses.append(Friendship.status_code == status.value)
        stmt = select(Friendship).where(and_(*clauses)).order_by(Friendship.friend_id.asc())
        async with self.postgres.session() as session:
            rows = (await session.scalars(stmt)).all()
        return [self._to_edge(row) for row in rows]

    async def get_edge(self, penguin_id: int, friend_id: int) -> FriendshipEdge | None:
        async with self.postgres.session() as session:
            stmt = select(Friendship).where(
                Friendship.penguin_id == penguin_id,
                Friendship.friend_id == friend_id,
            )
            row = (await session.scalars(stmt)).first()
        return None if row is None else self._to_edge(row)

    async def upsert_edge(
        self,
        penguin_id: int,
        friend_id: int,
        status: FriendshipStatus,
    ) -> FriendshipEdge:
        if penguin_id == friend_id:
            raise ValueError("cannot friend self")
        async with self.postgres.session() as session, session.begin():
            stmt = select(Friendship).where(
                Friendship.penguin_id == penguin_id,
                Friendship.friend_id == friend_id,
            )
            row = (await session.scalars(stmt)).first()
            if row is None:
                row = Friendship(
                    penguin_id=penguin_id,
                    friend_id=friend_id,
                    status_code=status.value,
                )
                session.add(row)
            else:
                row.status_code = status.value
            await session.flush()
            return self._to_edge(row)

    async def remove_edge(self, penguin_id: int, friend_id: int) -> bool:
        async with self.postgres.session() as session, session.begin():
            result = await session.execute(
                delete(Friendship).where(
                    Friendship.penguin_id == penguin_id,
                    Friendship.friend_id == friend_id,
                )
            )
            return int(getattr(result, "rowcount", 0) or 0) > 0

    async def remove_pair(self, penguin_id: int, friend_id: int) -> int:
        async with self.postgres.session() as session, session.begin():
            result = await session.execute(
                delete(Friendship).where(
                    or_(
                        and_(
                            Friendship.penguin_id == penguin_id,
                            Friendship.friend_id == friend_id,
                        ),
                        and_(
                            Friendship.penguin_id == friend_id,
                            Friendship.friend_id == penguin_id,
                        ),
                    )
                )
            )
            return int(getattr(result, "rowcount", 0) or 0)


@dataclass
class FriendService:
    """Domain façade: friend list / add-remove stubs / Redis presence + jump target."""

    store: FriendStore = field(default_factory=MemoryFriendStore)
    presence: PresenceService | None = None
    registry: WorldRegistry | None = None

    async def list_friends(
        self,
        penguin_id: int,
        *,
        status: FriendshipStatus | None = FriendshipStatus.ACCEPTED,
    ) -> list[FriendshipEdge]:
        return await self.store.list_edges(penguin_id, status=status)

    async def get_friendship(
        self,
        penguin_id: int,
        friend_id: int,
    ) -> FriendshipEdge | None:
        return await self.store.get_edge(penguin_id, friend_id)

    async def add_friend(self, penguin_id: int, friend_id: int) -> FriendshipEdge:
        """Stub: create a pending outbound request (no notify plane yet)."""
        existing = await self.store.get_edge(penguin_id, friend_id)
        if existing is not None and existing.status is FriendshipStatus.ACCEPTED:
            return existing
        if existing is not None and existing.status is FriendshipStatus.BLOCKED:
            raise ValueError("friend edge is blocked")
        return await self.store.upsert_edge(
            penguin_id,
            friend_id,
            FriendshipStatus.PENDING,
        )

    async def accept_friend(self, penguin_id: int, friend_id: int) -> FriendshipEdge | None:
        """Stub: accept inbound pending request and mirror an accepted reverse edge."""
        inbound = await self.store.get_edge(friend_id, penguin_id)
        if inbound is None or inbound.status is not FriendshipStatus.PENDING:
            return None
        await self.store.upsert_edge(friend_id, penguin_id, FriendshipStatus.ACCEPTED)
        return await self.store.upsert_edge(
            penguin_id,
            friend_id,
            FriendshipStatus.ACCEPTED,
        )

    async def remove_friend(self, penguin_id: int, friend_id: int) -> int:
        """Stub: drop both directed edges for the pair."""
        return await self.store.remove_pair(penguin_id, friend_id)

    async def resolve_world_id(self, penguin_id: int) -> str | None:
        """Locate the live world id via registry ``users:{id}`` membership when possible."""
        if self.presence is None:
            return None
        if self.registry is not None:
            for live in await self.registry.list_instances():
                if await self.presence.member_of_world(penguin_id, live.world_id):
                    return live.world_id
        # Fallback: PresenceService's configured world (single-world boots).
        if await self.presence.member_of_world(penguin_id, self.presence.world_id):
            return self.presence.world_id
        place = await self.presence.get_place(penguin_id)
        if place is None:
            return None
        if self.registry is not None:
            by_place = await self.registry.get(place)
            if by_place is not None:
                return by_place.world_id
        if place == self.presence.world_id:
            return place
        return None

    async def presence_of(self, friend_id: int) -> FriendPresence:
        if self.presence is None:
            return FriendPresence(friend_id=friend_id, online=False)
        place = await self.presence.get_place(friend_id)
        if place is None:
            return FriendPresence(friend_id=friend_id, online=False)
        world_id = await self.resolve_world_id(friend_id)
        return FriendPresence(
            friend_id=friend_id,
            online=True,
            place=place,
            world_id=world_id,
        )

    async def list_presence(
        self,
        penguin_id: int,
        *,
        status: FriendshipStatus | None = FriendshipStatus.ACCEPTED,
    ) -> list[tuple[FriendshipEdge, FriendPresence]]:
        edges = await self.list_friends(penguin_id, status=status)
        return [(edge, await self.presence_of(edge.friend_id)) for edge in edges]

    async def jump_target(
        self,
        penguin_id: int,
        friend_id: int,
    ) -> FriendJumpTarget | None:
        """Return host:port for an accepted online friend, or ``None`` if not friends."""
        edge = await self.store.get_edge(penguin_id, friend_id)
        if edge is None or edge.status is not FriendshipStatus.ACCEPTED:
            return None
        presence = await self.presence_of(friend_id)
        if not presence.online:
            return FriendJumpTarget(friend_id=friend_id, online=False)
        instance: WorldInstance | None = None
        if presence.world_id is not None and self.registry is not None:
            instance = await self.registry.get(presence.world_id)
        if instance is None:
            return FriendJumpTarget(
                friend_id=friend_id,
                online=True,
                world_id=presence.world_id,
                place=presence.place,
            )
        return FriendJumpTarget(
            friend_id=friend_id,
            online=True,
            world_id=instance.world_id,
            host=instance.host,
            port=instance.port,
            place=presence.place,
            world_name=instance.name,
        )


__all__ = [
    "FriendJumpTarget",
    "FriendPresence",
    "FriendService",
    "FriendStore",
    "FriendshipEdge",
    "MemoryFriendStore",
    "PostgresFriendStore",
]
