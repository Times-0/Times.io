"""Studio playlist broadcast stub (`broadcastingmusictracks`)."""

from __future__ import annotations

from timesio.domain.music import MusicTrackRecord, broadcast_tracks_payload
from timesio.domain.session import Session
from timesio.domain.world import WorldEngine
from timesio.enums import MusicTrackAction
from timesio.protocol.codec import DecodedPacket
from timesio.protocol.handlers.musictrack._room import room_id_for
from timesio.protocol.handlers.musictrack.router import musictrack_router
from timesio.protocol.packets import BroadcastingMusicTracksPacket


def _playlist_position(owner_id: int, tracks: list[MusicTrackRecord]) -> int:
    for index, track in enumerate(tracks):
        if track.owner_id == owner_id:
            return index + 1
    return -1


@musictrack_router.on(MusicTrackAction.BROADCASTING_MUSIC_TRACKS)
async def broadcasting_music_tracks(
    packet: DecodedPacket,
    session: Session,
    engine: WorldEngine,
) -> None:
    """``musictrack#broadcastingmusictracks`` — shared playlist snapshot stub.

    Full timed broadcast loop / Dance Club queue lands with the Sound Studio
    engine; this stub returns the current shared tracks of online penguins.
    """
    player = session.player
    if player is None or engine.music is None:
        return
    nicknames = {
        pid: (sess.player.nickname if sess.player is not None else str(pid))
        for pid, sess in engine.players.items()
    }
    tracks = await engine.music.list_shared(list(nicknames.keys()))
    if not tracks:
        await session.write(
            BroadcastingMusicTracksPacket(
                track_count=0,
                playlist_position=-1,
                tracks="",
                room_id=room_id_for(session, packet),
            )
        )
        return
    await session.write(
        BroadcastingMusicTracksPacket(
            track_count=len(tracks),
            playlist_position=_playlist_position(player.penguin_id, tracks),
            tracks=broadcast_tracks_payload(tracks, nicknames),
            room_id=room_id_for(session, packet),
        )
    )


__all__ = ["broadcasting_music_tracks"]
