"""Share / delete music tracks (`sharemymusictrack` / `deletetrack`)."""

from __future__ import annotations

from timesio.domain.music import parse_track_wire_id
from timesio.domain.session import Session
from timesio.domain.world import WorldEngine
from timesio.enums import MusicTrackAction
from timesio.protocol.codec import DecodedPacket
from timesio.protocol.handlers.musictrack import DeleteTrackBody, ShareMyMusicTrackBody
from timesio.protocol.handlers.musictrack._room import room_id_for
from timesio.protocol.handlers.musictrack.router import musictrack_router
from timesio.protocol.packets import DeleteTrackPacket, ShareMyMusicTrackPacket


@musictrack_router.on(MusicTrackAction.SHARE_MY_MUSIC_TRACK)
async def share_my_music_track(
    body: ShareMyMusicTrackBody,
    packet: DecodedPacket,
    session: Session,
    engine: WorldEngine,
) -> None:
    """``musictrack#sharemymusictrack`` — toggle sharing (one shared track)."""
    player = session.player
    if player is None or engine.music is None:
        return
    try:
        track_id = parse_track_wire_id(body.track_wire_id)
    except ValueError:
        return
    sharing = bool(body.sharing)
    updated = await engine.music.set_sharing(
        player.penguin_id,
        track_id,
        sharing,
    )
    if updated is None:
        return
    if engine.dance_club is not None:
        await engine.dance_club.on_share_changed(
            track_id,
            player.penguin_id,
            sharing,
        )
    await session.write(
        ShareMyMusicTrackPacket(success=1, room_id=room_id_for(session, packet))
    )


@musictrack_router.on(MusicTrackAction.DELETE_TRACK)
async def delete_track(
    body: DeleteTrackBody,
    packet: DecodedPacket,
    session: Session,
    engine: WorldEngine,
) -> None:
    """``musictrack#deletetrack`` — remove an owned track."""
    player = session.player
    if player is None or engine.music is None:
        return
    try:
        track_id = parse_track_wire_id(body.track_wire_id)
    except ValueError:
        return
    ok = await engine.music.delete(player.penguin_id, track_id)
    if not ok:
        return
    await session.write(
        DeleteTrackPacket(success=1, room_id=room_id_for(session, packet))
    )


__all__ = ["delete_track", "share_my_music_track"]
