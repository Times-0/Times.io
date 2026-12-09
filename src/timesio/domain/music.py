"""Sound Studio music-track domain: owned scores, sharing, likes.

Clean-room contracts from MIT Houdini ``music.py`` + ProtocolCP Music Track
shapes (not Timeline GPL). Pattern text remains in Postgres; optional
``ObjectStorePort`` mirrors large patterns via :class:`MusicPatternBlobService`.
Timed Dance Club broadcast lives in :mod:`timesio.domain.dance_club`.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import UTC, date, datetime
from typing import Protocol

from sqlalchemy import delete, func, select

from timesio.domain.object_store import MusicPatternBlobService, ObjectStorePort
from timesio.errors import DomainError, WireError
from timesio.infra.models.music import MusicTrack, MusicTrackLike
from timesio.infra.postgres import PostgresPort

# Client wire id = ``10000`` + durable track id (Houdini / ProtocolCP).
TRACK_WIRE_ID_BASE = 10_000
MAX_TRACKS_PER_PENGUIN = 12
# Studio / deck room ext ids (product constants; handlers do not hard-gate stubs).
SOUND_STUDIO_ROOM_EXT_ID = 120
SOUND_STUDIO_DECK_EXT_ID = 898


class MusicTrackError(DomainError):
    """Music-track domain failure with an optional wire mapping."""

    def __init__(self, message: str, *, wire: WireError | None = None) -> None:
        self.wire = wire
        super().__init__(message)


@dataclass(frozen=True, slots=True)
class MusicTrackRecord:
    """One owned Sound Studio track + like count."""

    track_id: int
    owner_id: int
    name: str
    pattern: str
    sharing: bool = False
    likes: int = 0


def track_wire_id(track_id: int) -> str:
    """Client-facing track token ``10000{id}``."""
    return f"{TRACK_WIRE_ID_BASE}{track_id}"


def parse_track_wire_id(token: str | int) -> int:
    """Parse ``10000{id}`` (or bare int) into durable track id."""
    if isinstance(token, int):
        return token
    text = str(token).strip()
    if text.startswith(str(TRACK_WIRE_ID_BASE)) and len(text) > 5:
        return int(text[5:])
    return int(text)


def my_track_row(track: MusicTrackRecord) -> str:
    """``10000{id}|{name}|{sharing}|{likes}`` for ``getmymusictracks``."""
    return (
        f"{track_wire_id(track.track_id)}|{track.name}|"
        f"{int(track.sharing)}|{track.likes}"
    )


def shared_track_row(track: MusicTrackRecord, nickname: str) -> str:
    """``{owner}|{nick}|10000{id}|{likes}`` for ``getsharedmusictracks``."""
    return f"{track.owner_id}|{nickname}|{track_wire_id(track.track_id)}|{track.likes}"


def broadcast_track_row(track: MusicTrackRecord, nickname: str) -> str:
    """``{owner}|{nick}|{owner}|10000{id}|{likes}`` studio playlist row."""
    return (
        f"{track.owner_id}|{nickname}|{track.owner_id}|"
        f"{track_wire_id(track.track_id)}|{track.likes}"
    )


def my_tracks_payload(tracks: list[MusicTrackRecord]) -> str:
    return ",".join(my_track_row(t) for t in tracks)


def shared_tracks_payload(
    tracks: list[MusicTrackRecord],
    nicknames: dict[int, str],
) -> str:
    return ",".join(
        shared_track_row(t, nicknames.get(t.owner_id, str(t.owner_id))) for t in tracks
    )


def broadcast_tracks_payload(
    tracks: list[MusicTrackRecord],
    nicknames: dict[int, str],
) -> str:
    return ",".join(
        broadcast_track_row(t, nicknames.get(t.owner_id, str(t.owner_id)))
        for t in tracks
    )


# Stub checksum: reverse + hex length marker (not production MD5). Full client
# hash verify lands with the Sound Studio engine / blob path.
def stub_pattern_checksum(pattern: str) -> str:
    """Deterministic placeholder checksum for stub save/load round-trips."""
    reversed_pat = pattern[::-1]
    digest = f"{len(reversed_pat):08x}{reversed_pat[:24]}"
    padded = (digest + "0" * 32)[:32]
    return padded[16:32] + padded[0:16]


class MusicTrackStore(Protocol):
    """Persistence port for music tracks + likes (Postgres SoR)."""

    async def list_owned(self, owner_id: int) -> list[MusicTrackRecord]: ...

    async def list_shared(self, owner_ids: list[int]) -> list[MusicTrackRecord]: ...

    async def get(self, owner_id: int, track_id: int) -> MusicTrackRecord | None: ...

    async def save(
        self,
        owner_id: int,
        name: str,
        pattern: str,
    ) -> MusicTrackRecord: ...

    async def set_sharing(
        self,
        owner_id: int,
        track_id: int,
        sharing: bool,
    ) -> MusicTrackRecord | None: ...

    async def clear_sharing(self, owner_id: int) -> None: ...

    async def delete(self, owner_id: int, track_id: int) -> bool: ...

    async def like_count(self, track_id: int) -> int: ...

    async def can_like_today(self, penguin_id: int, track_id: int) -> bool: ...

    async def add_like(self, penguin_id: int, track_id: int) -> int: ...


@dataclass
class MemoryMusicTrackStore:
    """Process-local tracks + likes for unit tests and stubs."""

    _next_id: int = 1
    tracks: dict[int, MusicTrackRecord] = field(default_factory=dict)
    likes: dict[tuple[int, int], date] = field(default_factory=dict)

    def _with_likes(self, track: MusicTrackRecord) -> MusicTrackRecord:
        count = sum(1 for (_p, tid), _d in self.likes.items() if tid == track.track_id)
        if count == track.likes:
            return track
        return MusicTrackRecord(
            track_id=track.track_id,
            owner_id=track.owner_id,
            name=track.name,
            pattern=track.pattern,
            sharing=track.sharing,
            likes=count,
        )

    async def list_owned(self, owner_id: int) -> list[MusicTrackRecord]:
        rows = [
            self._with_likes(t)
            for t in sorted(self.tracks.values(), key=lambda r: r.track_id)
            if t.owner_id == owner_id
        ]
        return rows

    async def list_shared(self, owner_ids: list[int]) -> list[MusicTrackRecord]:
        owners = set(owner_ids)
        return [
            self._with_likes(t)
            for t in sorted(self.tracks.values(), key=lambda r: r.track_id)
            if t.owner_id in owners and t.sharing
        ]

    async def get(self, owner_id: int, track_id: int) -> MusicTrackRecord | None:
        track = self.tracks.get(track_id)
        if track is None or track.owner_id != owner_id:
            return None
        return self._with_likes(track)

    async def save(
        self,
        owner_id: int,
        name: str,
        pattern: str,
    ) -> MusicTrackRecord:
        owned = [t for t in self.tracks.values() if t.owner_id == owner_id]
        if len(owned) >= MAX_TRACKS_PER_PENGUIN:
            raise MusicTrackError("track limit", wire=WireError.MAX_QUANTITY)
        track_id = self._next_id
        self._next_id += 1
        record = MusicTrackRecord(
            track_id=track_id,
            owner_id=owner_id,
            name=name,
            pattern=pattern,
            sharing=False,
            likes=0,
        )
        self.tracks[track_id] = record
        return record

    async def set_sharing(
        self,
        owner_id: int,
        track_id: int,
        sharing: bool,
    ) -> MusicTrackRecord | None:
        track = self.tracks.get(track_id)
        if track is None or track.owner_id != owner_id:
            return None
        updated = MusicTrackRecord(
            track_id=track.track_id,
            owner_id=track.owner_id,
            name=track.name,
            pattern=track.pattern,
            sharing=sharing,
            likes=track.likes,
        )
        self.tracks[track_id] = updated
        return self._with_likes(updated)

    async def clear_sharing(self, owner_id: int) -> None:
        for tid, track in list(self.tracks.items()):
            if track.owner_id == owner_id and track.sharing:
                self.tracks[tid] = MusicTrackRecord(
                    track_id=track.track_id,
                    owner_id=track.owner_id,
                    name=track.name,
                    pattern=track.pattern,
                    sharing=False,
                    likes=track.likes,
                )

    async def delete(self, owner_id: int, track_id: int) -> bool:
        track = self.tracks.get(track_id)
        if track is None or track.owner_id != owner_id:
            return False
        del self.tracks[track_id]
        for key in [k for k in self.likes if k[1] == track_id]:
            del self.likes[key]
        return True

    async def like_count(self, track_id: int) -> int:
        return sum(1 for (_p, tid) in self.likes if tid == track_id)

    async def can_like_today(self, penguin_id: int, track_id: int) -> bool:
        liked_on = self.likes.get((penguin_id, track_id))
        if liked_on is None:
            return True
        return liked_on < date.today()

    async def add_like(self, penguin_id: int, track_id: int) -> int:
        self.likes[(penguin_id, track_id)] = date.today()
        return await self.like_count(track_id)


@dataclass
class PostgresMusicTrackStore:
    """Postgres-backed ``music_tracks`` + ``music_track_likes``."""

    postgres: PostgresPort

    @staticmethod
    def _to_record(row: MusicTrack, likes: int) -> MusicTrackRecord:
        return MusicTrackRecord(
            track_id=int(row.id),
            owner_id=int(row.penguin_id),
            name=str(row.name),
            pattern=str(row.pattern),
            sharing=bool(row.sharing),
            likes=likes,
        )

    async def _likes_map(self, track_ids: list[int]) -> dict[int, int]:
        if not track_ids:
            return {}
        stmt = (
            select(MusicTrackLike.track_id, func.count())
            .where(MusicTrackLike.track_id.in_(track_ids))
            .group_by(MusicTrackLike.track_id)
        )
        async with self.postgres.session() as session:
            rows = (await session.execute(stmt)).all()
        return {int(tid): int(count) for tid, count in rows}

    async def list_owned(self, owner_id: int) -> list[MusicTrackRecord]:
        stmt = (
            select(MusicTrack)
            .where(MusicTrack.penguin_id == owner_id)
            .order_by(MusicTrack.id.asc())
        )
        async with self.postgres.session() as session:
            rows = list((await session.scalars(stmt)).all())
        likes = await self._likes_map([int(r.id) for r in rows])
        return [self._to_record(r, likes.get(int(r.id), 0)) for r in rows]

    async def list_shared(self, owner_ids: list[int]) -> list[MusicTrackRecord]:
        if not owner_ids:
            return []
        stmt = (
            select(MusicTrack)
            .where(
                MusicTrack.penguin_id.in_(owner_ids),
                MusicTrack.sharing.is_(True),
            )
            .order_by(MusicTrack.id.asc())
        )
        async with self.postgres.session() as session:
            rows = list((await session.scalars(stmt)).all())
        likes = await self._likes_map([int(r.id) for r in rows])
        return [self._to_record(r, likes.get(int(r.id), 0)) for r in rows]

    async def get(self, owner_id: int, track_id: int) -> MusicTrackRecord | None:
        async with self.postgres.session() as session:
            row = await session.get(MusicTrack, track_id)
        if row is None or int(row.penguin_id) != owner_id:
            return None
        likes = await self.like_count(track_id)
        return self._to_record(row, likes)

    async def save(
        self,
        owner_id: int,
        name: str,
        pattern: str,
    ) -> MusicTrackRecord:
        async with self.postgres.session() as session, session.begin():
            count = await session.scalar(
                select(func.count())
                .select_from(MusicTrack)
                .where(MusicTrack.penguin_id == owner_id)
            )
            if int(count or 0) >= MAX_TRACKS_PER_PENGUIN:
                raise MusicTrackError("track limit", wire=WireError.MAX_QUANTITY)
            row = MusicTrack(
                penguin_id=owner_id,
                name=name,
                pattern=pattern,
                sharing=False,
            )
            session.add(row)
            await session.flush()
            return self._to_record(row, 0)

    async def set_sharing(
        self,
        owner_id: int,
        track_id: int,
        sharing: bool,
    ) -> MusicTrackRecord | None:
        async with self.postgres.session() as session, session.begin():
            row = await session.get(MusicTrack, track_id)
            if row is None or int(row.penguin_id) != owner_id:
                return None
            row.sharing = sharing
            row.updated_at = datetime.now(UTC)
            await session.flush()
            likes = await self.like_count(track_id)
            return self._to_record(row, likes)

    async def clear_sharing(self, owner_id: int) -> None:
        async with self.postgres.session() as session, session.begin():
            rows = (
                await session.scalars(
                    select(MusicTrack).where(MusicTrack.penguin_id == owner_id)
                )
            ).all()
            now = datetime.now(UTC)
            for row in rows:
                if row.sharing:
                    row.sharing = False
                    row.updated_at = now

    async def delete(self, owner_id: int, track_id: int) -> bool:
        async with self.postgres.session() as session, session.begin():
            row = await session.get(MusicTrack, track_id)
            if row is None or int(row.penguin_id) != owner_id:
                return False
            await session.execute(
                delete(MusicTrackLike).where(MusicTrackLike.track_id == track_id)
            )
            await session.delete(row)
        return True

    async def like_count(self, track_id: int) -> int:
        stmt = (
            select(func.count())
            .select_from(MusicTrackLike)
            .where(MusicTrackLike.track_id == track_id)
        )
        async with self.postgres.session() as session:
            return int(await session.scalar(stmt) or 0)

    async def can_like_today(self, penguin_id: int, track_id: int) -> bool:
        yesterday = datetime.combine(date.today(), datetime.min.time(), tzinfo=UTC)
        stmt = select(MusicTrackLike).where(
            MusicTrackLike.penguin_id == penguin_id,
            MusicTrackLike.track_id == track_id,
            MusicTrackLike.liked_at > yesterday,
        )
        async with self.postgres.session() as session:
            row = (await session.scalars(stmt)).first()
        return row is None

    async def add_like(self, penguin_id: int, track_id: int) -> int:
        async with self.postgres.session() as session, session.begin():
            session.add(
                MusicTrackLike(
                    penguin_id=penguin_id,
                    track_id=track_id,
                    liked_at=datetime.now(UTC),
                )
            )
        return await self.like_count(track_id)


@dataclass
class MusicTrackService:
    """Domain façade for Sound Studio music tracks (+ optional pattern blobs)."""

    store: MusicTrackStore = field(default_factory=MemoryMusicTrackStore)
    blobs: ObjectStorePort | None = None
    mirror_patterns_to_blobs: bool = False

    @property
    def pattern_blobs(self) -> MusicPatternBlobService | None:
        if self.blobs is None:
            return None
        return MusicPatternBlobService(store=self.blobs)

    async def list_owned(self, owner_id: int) -> list[MusicTrackRecord]:
        return await self.store.list_owned(owner_id)

    async def list_shared(self, owner_ids: list[int]) -> list[MusicTrackRecord]:
        return await self.store.list_shared(owner_ids)

    async def get(self, owner_id: int, track_id: int) -> MusicTrackRecord | None:
        return await self.store.get(owner_id, track_id)

    async def save(
        self,
        owner_id: int,
        name: str,
        pattern: str,
        pattern_hash: str,
    ) -> MusicTrackRecord:
        name = name.strip()
        if not name or not pattern or not pattern_hash:
            raise MusicTrackError("invalid track", wire=WireError.ITEM_NOT_FOUND)
        # Stub: accept any non-empty client hash. Strict MD5-swap verify can
        # reuse ObjectStore etags when blob mirroring is enabled.
        _ = pattern_hash
        record = await self.store.save(owner_id, name, pattern)
        archive = self.pattern_blobs
        if archive is not None and self.mirror_patterns_to_blobs:
            await archive.put_pattern(owner_id, record.track_id, pattern)
        return record

    async def set_sharing(
        self,
        owner_id: int,
        track_id: int,
        sharing: bool,
    ) -> MusicTrackRecord | None:
        if sharing:
            await self.store.clear_sharing(owner_id)
        return await self.store.set_sharing(owner_id, track_id, sharing)

    async def delete(self, owner_id: int, track_id: int) -> bool:
        ok = await self.store.delete(owner_id, track_id)
        archive = self.pattern_blobs
        if ok and archive is not None:
            await archive.delete_pattern(owner_id, track_id)
        return ok

    async def can_like(self, penguin_id: int, track_id: int) -> bool:
        return await self.store.can_like_today(penguin_id, track_id)

    async def like(self, penguin_id: int, owner_id: int, track_id: int) -> int | None:
        track = await self.store.get(owner_id, track_id)
        if track is None:
            return None
        if not await self.store.can_like_today(penguin_id, track_id):
            return None
        return await self.store.add_like(penguin_id, track_id)

    def pattern_checksum(self, pattern: str) -> str:
        return stub_pattern_checksum(pattern)


__all__ = [
    "MAX_TRACKS_PER_PENGUIN",
    "SOUND_STUDIO_DECK_EXT_ID",
    "SOUND_STUDIO_ROOM_EXT_ID",
    "TRACK_WIRE_ID_BASE",
    "MemoryMusicTrackStore",
    "MusicTrackError",
    "MusicTrackRecord",
    "MusicTrackService",
    "MusicTrackStore",
    "PostgresMusicTrackStore",
    "broadcast_tracks_payload",
    "my_tracks_payload",
    "parse_track_wire_id",
    "shared_tracks_payload",
    "stub_pattern_checksum",
    "track_wire_id",
]
