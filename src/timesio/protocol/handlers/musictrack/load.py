"""Load one music track score (`loadmusictrack`)."""

from __future__ import annotations

from timesio.domain.music import parse_track_wire_id
from timesio.domain.session import Session
from timesio.domain.world import WorldEngine
from timesio.enums import MusicTrackAction
from timesio.protocol.codec import DecodedPacket
from timesio.protocol.handlers.musictrack import LoadMusicTrackBody
from timesio.protocol.handlers.musictrack._room import room_id_for
from timesio.protocol.handlers.musictrack.router import musictrack_router
from timesio.protocol.packets import LoadMusicTrackPacket


@musictrack_router.on(MusicTrackAction.LOAD_MUSIC_TRACK)
async def load_music_track(
    body: LoadMusicTrackBody,
    packet: DecodedPacket,
    session: Session,
    engine: WorldEngine,
) -> None:
    """``musictrack#loadmusictrack`` — pattern + stub checksum for playback."""
    if session.player is None or engine.music is None:
        return
    try:
        track_id = parse_track_wire_id(body.track_wire_id)
    except ValueError:
        return
    track = await engine.music.get(body.owner_id, track_id)
    if track is None:
        return
    await session.write(
        LoadMusicTrackPacket(
            track_id=track.track_id,
            name=track.name,
            sharing=int(track.sharing),
            pattern=track.pattern,
            pattern_hash=engine.music.pattern_checksum(track.pattern),
            likes=track.likes,
            room_id=room_id_for(session, packet),
        )
    )


__all__ = ["load_music_track"]
