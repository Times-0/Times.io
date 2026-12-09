"""Save a music track (`savemymusictrack`)."""

from __future__ import annotations

from timesio.domain.music import MusicTrackError
from timesio.domain.session import Session
from timesio.domain.world import WorldEngine
from timesio.enums import MusicTrackAction
from timesio.protocol.codec import DecodedPacket
from timesio.protocol.handlers.musictrack import SaveMyMusicTrackBody
from timesio.protocol.handlers.musictrack._room import room_id_for
from timesio.protocol.handlers.musictrack.router import musictrack_router
from timesio.protocol.packets import SaveMyMusicTrackPacket


@musictrack_router.on(MusicTrackAction.SAVE_MY_MUSIC_TRACK)
async def save_my_music_track(
    body: SaveMyMusicTrackBody,
    packet: DecodedPacket,
    session: Session,
    engine: WorldEngine,
) -> None:
    """``musictrack#savemymusictrack`` — persist a new owned track (max 12)."""
    player = session.player
    if player is None or engine.music is None:
        return
    try:
        track = await engine.music.save(
            player.penguin_id,
            body.name,
            body.pattern,
            body.pattern_hash,
        )
    except MusicTrackError:
        return
    await session.write(
        SaveMyMusicTrackPacket(
            track_id=track.track_id,
            room_id=room_id_for(session, packet),
        )
    )


__all__ = ["save_my_music_track"]
