"""Dance Club / Sound Studio timed playlist broadcast engine.

Clean-room contracts from MIT Houdini ``SoundStudio`` (``music.py``): room 120
playlist of shared tracks owned by occupants, rotate after song length derived
from the pattern tail, push ``broadcastingmusictracks`` via packet types (no
raw XT f-strings). Night Club / Dance Club product name maps to Sound Studio
room ``SOUND_STUDIO_ROOM_EXT_ID`` (120).
"""

from __future__ import annotations

import asyncio
import contextlib
from collections.abc import Awaitable, Callable, Iterable
from dataclasses import dataclass, field

from pydantic import BaseModel, ConfigDict, Field

from timesio.domain.music import (
    SOUND_STUDIO_ROOM_EXT_ID,
    MusicTrackRecord,
    MusicTrackService,
    broadcast_tracks_payload,
)
from timesio.domain.room import RoomService
from timesio.domain.session import Session
from timesio.errors import DomainError
from timesio.protocol.packets import BroadcastingMusicTracksPacket

SleepFn = Callable[[float], Awaitable[None]]


class DanceClubError(DomainError):
    """Dance Club broadcast domain failure."""


class DanceClubPlaylistSnapshot(BaseModel):
    """Boundary DTO for a ``broadcastingmusictracks`` push."""

    model_config = ConfigDict(frozen=True)

    track_count: int = Field(ge=0)
    playlist_position: int
    tracks: str = ""
    room_ext_id: int = SOUND_STUDIO_ROOM_EXT_ID


def determine_song_length(pattern: str) -> float:
    """Seconds of playback from the pattern's final ``|hex`` duration field.

    Clean-room: Houdini ``determine_song_length`` — last segment after ``,`` then
    hex after ``|``, divided by 1000. Empty / ``0`` patterns yield ``0``.
    """
    text = pattern.strip()
    if not text or text == "0":
        return 0.0
    try:
        track_length = text.split(",")[-1]
        hex_part = track_length.split("|")[1]
        return int(hex_part, 16) / 1000.0
    except (IndexError, ValueError):
        return 0.0


@dataclass
class DanceClubBroadcastService:
    """Timed shared-track playlist for Sound Studio (room 120).

    ``start_broadcasting`` fans out the first snapshot and optionally schedules
    the rotation loop. Tests inject ``sleep`` / pass ``run_loop=False`` and call
    :meth:`broadcast_next_track` directly for deterministic advances.
    """

    music: MusicTrackService
    rooms: RoomService
    studio_ext_id: int = SOUND_STUDIO_ROOM_EXT_ID
    sleep: SleepFn = field(default=asyncio.sleep, repr=False)
    broadcasting: bool = False
    playlist: list[MusicTrackRecord] = field(default_factory=list)
    current_track: MusicTrackRecord | None = None
    nicknames: dict[int, str] = field(default_factory=dict)
    _task: asyncio.Task[None] | None = field(default=None, repr=False)

    def playlist_position(self, penguin_id: int) -> int:
        for index, track in enumerate(self.playlist):
            if track.owner_id == penguin_id:
                return index + 1
        return -1

    def snapshot_for(self, penguin_id: int) -> DanceClubPlaylistSnapshot:
        if not self.playlist:
            return DanceClubPlaylistSnapshot(
                track_count=0,
                playlist_position=-1,
                tracks="",
                room_ext_id=self.studio_ext_id,
            )
        return DanceClubPlaylistSnapshot(
            track_count=len(self.playlist),
            playlist_position=self.playlist_position(penguin_id),
            tracks=broadcast_tracks_payload(self.playlist, self.nicknames),
            room_ext_id=self.studio_ext_id,
        )

    def packet_for(self, penguin_id: int, *, room_id: int = -1) -> BroadcastingMusicTracksPacket:
        snap = self.snapshot_for(penguin_id)
        return BroadcastingMusicTracksPacket(
            track_count=snap.track_count,
            playlist_position=snap.playlist_position,
            tracks=snap.tracks,
            room_id=room_id,
        )

    async def refresh_playlist(self) -> None:
        """Rebuild playlist from shared tracks owned by current studio occupants."""
        room = self.rooms.get_by_ext(self.studio_ext_id)
        if room is None:
            self.playlist = []
            self.nicknames = {}
            return
        nicknames: dict[int, str] = {}
        owner_ids: list[int] = []
        for penguin_id, session in room.occupants.items():
            owner_ids.append(penguin_id)
            if session.player is not None:
                nicknames[penguin_id] = session.player.nickname
            else:
                nicknames[penguin_id] = str(penguin_id)
        self.nicknames = nicknames
        if not owner_ids:
            self.playlist = []
            return
        self.playlist = await self.music.list_shared(owner_ids)

    async def broadcast_next_track(self) -> DanceClubPlaylistSnapshot:
        """Rotate playlist front and push ``broadcastingmusictracks`` to the room."""
        await self.refresh_playlist()
        room = self.rooms.get_by_ext(self.studio_ext_id)
        if room is None or not room.occupants or not self.playlist:
            empty = DanceClubPlaylistSnapshot(
                track_count=0,
                playlist_position=-1,
                tracks="",
                room_ext_id=self.studio_ext_id,
            )
            if room is not None:
                await self._fanout(room.occupants.values())
            await self.stop_broadcasting()
            return empty

        if self.current_track is not None:
            current_pos = next(
                (
                    i
                    for i, track in enumerate(self.playlist)
                    if track.track_id == self.current_track.track_id
                ),
                None,
            )
            if current_pos is not None:
                front = self.playlist[current_pos + 1 :]
                end = self.playlist[: current_pos + 1]
                self.playlist = front + end

        self.current_track = self.playlist[0]
        await self._fanout(room.occupants.values())
        return self.snapshot_for(self.current_track.owner_id)

    async def _fanout(self, sessions: Iterable[Session]) -> None:
        for session in sessions:
            player = session.player
            if player is None:
                continue
            await session.write(self.packet_for(player.penguin_id, room_id=self.studio_ext_id))

    async def start_broadcasting(self, *, run_loop: bool = True) -> None:
        if self.broadcasting:
            return
        self.broadcasting = True
        await self.broadcast_next_track()
        if run_loop and self.broadcasting:
            self._task = asyncio.create_task(
                self._broadcast_loop(),
                name="timesio-dance-club-broadcast",
            )

    async def stop_broadcasting(self) -> None:
        self.broadcasting = False
        self.current_track = None
        task = self._task
        self._task = None
        if task is not None and task is not asyncio.current_task():
            task.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await task

    async def _broadcast_loop(self) -> None:
        while self.broadcasting:
            if self.current_track is None:
                break
            length = determine_song_length(self.current_track.pattern)
            if length > 0:
                await self.sleep(length)
            if not self.broadcasting:
                break
            await self.broadcast_next_track()

    async def on_share_changed(self, track_id: int, owner_id: int, sharing: bool) -> None:
        """Advance when the current track is unshared (Houdini share-handler parity)."""
        if not self.broadcasting or self.current_track is None:
            return
        if (
            not sharing
            and self.current_track.track_id == track_id
            and self.current_track.owner_id == owner_id
        ):
            await self.broadcast_next_track()


__all__ = [
    "DanceClubBroadcastService",
    "DanceClubError",
    "DanceClubPlaylistSnapshot",
    "determine_song_length",
]
