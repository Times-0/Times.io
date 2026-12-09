"""Studio playlist broadcast (`broadcastingmusictracks`) + Dance Club engine."""

from __future__ import annotations

from timesio.domain.music import broadcast_tracks_payload
from timesio.domain.session import Session
from timesio.domain.world import WorldEngine
from timesio.enums import MusicTrackAction
from timesio.protocol.codec import DecodedPacket
from timesio.protocol.handlers.musictrack._room import room_id_for
from timesio.protocol.handlers.musictrack.router import musictrack_router
from timesio.protocol.packets import BroadcastingMusicTracksPacket


@musictrack_router.on(MusicTrackAction.BROADCASTING_MUSIC_TRACKS)
async def broadcasting_music_tracks(
    packet: DecodedPacket,
    session: Session,
    engine: WorldEngine,
) -> None:
    """``musictrack#broadcastingmusictracks`` — Dance Club timed playlist.

    In Sound Studio (room 120): start / join the :class:`DanceClubBroadcastService`
    loop (Houdini ``SoundStudio`` parity). Outside the studio: return a one-shot
    shared-track snapshot of online owners (XT stub fallback).
    """
    player = session.player
    if player is None or engine.music is None:
        return

    room = engine.rooms.room_of(player.penguin_id)
    dance = engine.dance_club
    in_studio = (
        room is not None
        and dance is not None
        and room.ext_id == dance.studio_ext_id
    )

    if in_studio and dance is not None:
        if not dance.broadcasting:
            # Fan-out includes the requester; do not double-write.
            await dance.start_broadcasting(run_loop=True)
            return
        if not dance.playlist:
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
            dance.packet_for(player.penguin_id, room_id=room_id_for(session, packet))
        )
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
    position = -1
    for index, track in enumerate(tracks):
        if track.owner_id == player.penguin_id:
            position = index + 1
            break
    await session.write(
        BroadcastingMusicTracksPacket(
            track_count=len(tracks),
            playlist_position=position,
            tracks=broadcast_tracks_payload(tracks, nicknames),
            room_id=room_id_for(session, packet),
        )
    )


__all__ = ["broadcasting_music_tracks"]
