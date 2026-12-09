"""Like / can-like / refresh like counts for music tracks."""

from __future__ import annotations

from timesio.domain.music import parse_track_wire_id, track_wire_id
from timesio.domain.session import Session
from timesio.domain.world import WorldEngine
from timesio.enums import MusicTrackAction
from timesio.protocol.codec import DecodedPacket
from timesio.protocol.handlers.musictrack import CanLikeTrackBody
from timesio.protocol.handlers.musictrack._room import room_id_for
from timesio.protocol.handlers.musictrack.router import musictrack_router
from timesio.protocol.packets import (
    CanLikeTrackPacket,
    GetLikeCountForTrackPacket,
    LikeTrackPacket,
)


@musictrack_router.on(MusicTrackAction.CAN_LIKE_TRACK)
async def can_like_track(
    body: CanLikeTrackBody,
    packet: DecodedPacket,
    session: Session,
    engine: WorldEngine,
) -> None:
    """``musictrack#canliketrack`` — whether the sender may like today."""
    player = session.player
    if player is None or engine.music is None:
        return
    try:
        track_id = parse_track_wire_id(body.track_wire_id)
    except ValueError:
        return
    allowed = await engine.music.can_like(player.penguin_id, track_id)
    await session.write(
        CanLikeTrackPacket(
            track_id=track_id,
            allowed=int(allowed),
            room_id=room_id_for(session, packet),
        )
    )


@musictrack_router.on(MusicTrackAction.LIKE_TRACK)
async def like_track(
    body: CanLikeTrackBody,
    packet: DecodedPacket,
    session: Session,
    engine: WorldEngine,
) -> None:
    """``musictrack#liketrack`` — add a like and broadcast the new count."""
    player = session.player
    if player is None or engine.music is None:
        return
    try:
        track_id = parse_track_wire_id(body.track_wire_id)
    except ValueError:
        return
    likes = await engine.music.like(player.penguin_id, body.owner_id, track_id)
    if likes is None:
        return
    outbound = LikeTrackPacket(
        owner_id=body.owner_id,
        track_id=track_id,
        likes=likes,
        room_id=room_id_for(session, packet),
    )
    room = (
        None
        if player.room_id is None
        else engine.rooms.get_by_internal(player.room_id)
    )
    if room is None:
        await session.write(outbound)
        return
    await engine.rooms.broadcast(room, outbound)


@musictrack_router.on(MusicTrackAction.REFRESH_MY_TRACK_LIKES)
async def refresh_my_track_likes(
    packet: DecodedPacket,
    session: Session,
    engine: WorldEngine,
) -> None:
    """``musictrack#refreshmytracklikes`` — emit ``getlikecountfortrack`` per track."""
    player = session.player
    if player is None or engine.music is None:
        return
    tracks = await engine.music.list_owned(player.penguin_id)
    room = room_id_for(session, packet)
    for track in tracks:
        await session.write(
            GetLikeCountForTrackPacket(
                owner_id=player.penguin_id,
                track_wire_id=track_wire_id(track.track_id),
                likes=track.likes,
                room_id=room,
            )
        )


__all__ = ["can_like_track", "like_track", "refresh_my_track_likes"]
