"""List owned / shared music tracks (`getmymusictracks` / `getsharedmusictracks`)."""

from __future__ import annotations

from timesio.domain.music import my_tracks_payload, shared_tracks_payload
from timesio.domain.session import Session
from timesio.domain.world import WorldEngine
from timesio.enums import MusicTrackAction
from timesio.protocol.codec import DecodedPacket
from timesio.protocol.handlers.musictrack._room import room_id_for
from timesio.protocol.handlers.musictrack.router import musictrack_router
from timesio.protocol.packets import GetMyMusicTracksPacket, GetSharedMusicTracksPacket


@musictrack_router.on(MusicTrackAction.GET_MY_MUSIC_TRACKS)
async def get_my_music_tracks(
    packet: DecodedPacket,
    session: Session,
    engine: WorldEngine,
) -> None:
    """``musictrack#getmymusictracks`` — owned track catalog for the sender."""
    player = session.player
    if player is None or engine.music is None:
        return
    tracks = await engine.music.list_owned(player.penguin_id)
    await session.write(
        GetMyMusicTracksPacket(
            track_count=len(tracks),
            tracks=my_tracks_payload(tracks),
            room_id=room_id_for(session, packet),
        )
    )


@musictrack_router.on(MusicTrackAction.GET_SHARED_MUSIC_TRACKS)
async def get_shared_music_tracks(
    packet: DecodedPacket,
    session: Session,
    engine: WorldEngine,
) -> None:
    """``musictrack#getsharedmusictracks`` — shared tracks from online owners."""
    player = session.player
    if player is None or engine.music is None:
        return
    nicknames = {
        pid: (sess.player.nickname if sess.player is not None else str(pid))
        for pid, sess in engine.players.items()
    }
    tracks = await engine.music.list_shared(list(nicknames.keys()))
    await session.write(
        GetSharedMusicTracksPacket(
            track_count=len(tracks),
            tracks=shared_tracks_payload(tracks, nicknames),
            room_id=room_id_for(session, packet),
        )
    )


__all__ = ["get_my_music_tracks", "get_shared_music_tracks"]
