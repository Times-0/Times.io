"""Dance Club / Sound Studio timed broadcast engine."""

from __future__ import annotations

import pytest

from timesio.domain.dance_club import determine_song_length
from timesio.domain.music import (
    SOUND_STUDIO_ROOM_EXT_ID,
    MemoryMusicTrackStore,
    MusicTrackService,
)
from timesio.domain.player import PlayerRuntime
from timesio.domain.session import memory_session
from timesio.domain.world import WorldEngine
from timesio.enums import Capability, ConnectionPhase, MusicTrackAction, XtCategory, xt_action_key
from timesio.protocol.codec import decode_packet
from timesio.protocol.handlers import build_world_router
from timesio.protocol.packets import BroadcastingMusicTracksPacket
from timesio.protocol.router import HandlerDeps


def test_determine_song_length() -> None:
    assert determine_song_length("0") == 0.0
    assert determine_song_length("") == 0.0
    # 0x2710 ms = 10 seconds
    assert determine_song_length("0,FFFF|2710") == 10.0
    assert determine_song_length("bad") == 0.0


@pytest.mark.asyncio
async def test_broadcast_rotates_playlist_without_sleep_loop() -> None:
    sleeps: list[float] = []

    async def record_sleep(seconds: float) -> None:
        sleeps.append(seconds)

    engine = WorldEngine(world_id="1", capacity=20)
    assert engine.dance_club is not None
    engine.dance_club.sleep = record_sleep

    music = engine.music
    assert music is not None
    t1 = await music.save(1, "A", "0,FFFF|03e8", "h")  # 1s
    t2 = await music.save(2, "B", "0,FFFF|07d0", "h")  # 2s
    await music.set_sharing(1, t1.track_id, True)
    await music.set_sharing(2, t2.track_id, True)

    p1 = PlayerRuntime(penguin_id=1, nickname="alice", capability=Capability.AS3)
    p2 = PlayerRuntime(penguin_id=2, nickname="bob", capability=Capability.AS3)
    s1 = memory_session("s1", p1)
    s2 = memory_session("s2", p2)
    await engine.attach_session(s1, p1)
    await engine.attach_session(s2, p2)
    from timesio.domain.room import JoinResult

    joined = await engine.rooms.join(s1, SOUND_STUDIO_ROOM_EXT_ID)
    assert isinstance(joined, JoinResult)
    joined = await engine.rooms.join(s2, SOUND_STUDIO_ROOM_EXT_ID)
    assert isinstance(joined, JoinResult)

    dance = engine.dance_club
    await dance.start_broadcasting(run_loop=False)
    assert dance.broadcasting is True
    assert dance.current_track is not None
    first_id = dance.current_track.track_id
    assert any("broadcastingmusictracks" in line for line in s1.outbound)
    assert any("broadcastingmusictracks" in line for line in s2.outbound)

    s1.outbound.clear()
    s2.outbound.clear()
    await dance.broadcast_next_track()
    assert dance.current_track is not None
    assert dance.current_track.track_id != first_id
    assert sleeps == []

    # Unshare current → advance
    current = dance.current_track
    await music.set_sharing(current.owner_id, current.track_id, False)
    await dance.on_share_changed(current.track_id, current.owner_id, False)
    assert dance.current_track is not None
    assert dance.current_track.track_id == first_id

    await dance.stop_broadcasting()
    assert dance.broadcasting is False


@pytest.mark.asyncio
async def test_handler_starts_engine_in_studio() -> None:
    engine = WorldEngine(world_id="1", capacity=20)
    assert engine.music is not None and engine.dance_club is not None
    track = await engine.music.save(5, "Beat", "0,FFFF|64", "hash")
    await engine.music.set_sharing(5, track.track_id, True)

    player = PlayerRuntime(penguin_id=5, nickname="dj", capability=Capability.AS3)
    session = memory_session("dj", player)
    await engine.attach_session(session, player)
    session.phase = ConnectionPhase.WORLD
    await engine.rooms.join(session, SOUND_STUDIO_ROOM_EXT_ID)

    router = build_world_router()
    deps = HandlerDeps().bind(session, engine)
    session.outbound.clear()
    ok = await router.dispatch(
        ConnectionPhase.WORLD,
        decode_packet("%xt%musictrack%broadcastingmusictracks%-1%"),
        deps,
        session=session,
    )
    assert ok
    assert engine.dance_club.broadcasting is True
    assert session.outbound[-1] == BroadcastingMusicTracksPacket(
        track_count=1,
        playlist_position=1,
        tracks="5|dj|5|100001|0",
        room_id=SOUND_STUDIO_ROOM_EXT_ID,
    ).encode()

    # Second request while live: snapshot for requester only (no restart).
    session.outbound.clear()
    ok = await router.dispatch(
        ConnectionPhase.WORLD,
        decode_packet("%xt%musictrack%broadcastingmusictracks%-1%"),
        deps,
        session=session,
    )
    assert ok
    assert session.outbound[-1].startswith("%xt%broadcastingmusictracks%")
    await engine.dance_club.stop_broadcasting()


@pytest.mark.asyncio
async def test_empty_studio_stops_broadcast() -> None:
    engine = WorldEngine(
        world_id="1",
        capacity=10,
        music=MusicTrackService(store=MemoryMusicTrackStore()),
    )
    assert engine.dance_club is not None
    player = PlayerRuntime(penguin_id=1, nickname="solo", capability=Capability.AS2)
    session = memory_session("solo", player)
    await engine.attach_session(session, player)
    await engine.rooms.join(session, SOUND_STUDIO_ROOM_EXT_ID)
    await engine.dance_club.start_broadcasting(run_loop=False)
    assert engine.dance_club.broadcasting is False
    assert any(
        line == BroadcastingMusicTracksPacket(room_id=SOUND_STUDIO_ROOM_EXT_ID).encode()
        or line
        == BroadcastingMusicTracksPacket(
            track_count=0,
            playlist_position=-1,
            tracks="",
            room_id=SOUND_STUDIO_ROOM_EXT_ID,
        ).encode()
        for line in session.outbound
    )


def test_musictrack_broadcast_action_key() -> None:
    assert (
        xt_action_key(XtCategory.MUSIC_TRACK, MusicTrackAction.BROADCASTING_MUSIC_TRACKS)
        == "musictrack#broadcastingmusictracks"
    )
