"""Sound Studio music-track XT handlers (`musictrack#`) — AS2 + AS3 stubs."""

from __future__ import annotations

import pytest

from timesio.domain.music import (
    MemoryMusicTrackStore,
    MusicTrackService,
    track_wire_id,
)
from timesio.domain.player import PlayerRuntime
from timesio.domain.session import memory_session
from timesio.domain.world import WorldEngine
from timesio.enums import (
    Capability,
    ConnectionPhase,
    MusicTrackAction,
    XtCategory,
    xt_action_key,
)
from timesio.protocol.codec import decode_packet
from timesio.protocol.handlers import (
    CanLikeTrackBody,
    LoadMusicTrackBody,
    SaveMyMusicTrackBody,
    ShareMyMusicTrackBody,
    build_world_router,
    musictrack_router,
)
from timesio.protocol.packets import (
    BroadcastingMusicTracksPacket,
    CanLikeTrackPacket,
    DeleteTrackPacket,
    GetLikeCountForTrackPacket,
    GetMyMusicTracksPacket,
    GetSharedMusicTracksPacket,
    LikeTrackPacket,
    LoadMusicTrackPacket,
    SaveMyMusicTrackPacket,
    ShareMyMusicTrackPacket,
)
from timesio.protocol.router import HandlerDeps, body_from_packet


def _player(pid: int, **kwargs: object) -> PlayerRuntime:
    kwargs.setdefault("nickname", f"p{pid}")
    return PlayerRuntime(penguin_id=pid, **kwargs)  # type: ignore[arg-type]


def _engine() -> WorldEngine:
    store = MemoryMusicTrackStore()
    service = MusicTrackService(store=store)
    return WorldEngine(world_id="1", capacity=50, music=service)


def test_musictrack_action_keys_and_bodies() -> None:
    assert (
        xt_action_key(XtCategory.MUSIC_TRACK, MusicTrackAction.GET_MY_MUSIC_TRACKS)
        == "musictrack#getmymusictracks"
    )
    assert (
        xt_action_key(XtCategory.MUSIC_TRACK, MusicTrackAction.SAVE_MY_MUSIC_TRACK)
        == "musictrack#savemymusictrack"
    )
    assert XtCategory.MUSIC_TRACK.value == "musictrack"
    assert XtCategory.MESSAGE.value == "m"

    body = body_from_packet(
        SaveMyMusicTrackBody,
        decode_packet("%xt%musictrack%savemymusictrack%-1%Song%0,FFFF|1%abc%"),
    )
    assert isinstance(body, SaveMyMusicTrackBody)
    assert body.name == "Song"
    assert body.pattern == "0,FFFF|1"
    assert body.pattern_hash == "abc"

    load = body_from_packet(
        LoadMusicTrackBody,
        decode_packet("%xt%musictrack%loadmusictrack%-1%7%100001%"),
    )
    assert isinstance(load, LoadMusicTrackBody)
    assert load.owner_id == 7
    assert load.track_wire_id == "100001"

    share = body_from_packet(
        ShareMyMusicTrackBody,
        decode_packet("%xt%musictrack%sharemymusictrack%-1%100001%1%"),
    )
    assert isinstance(share, ShareMyMusicTrackBody)
    assert share.sharing == 1

    like = body_from_packet(
        CanLikeTrackBody,
        decode_packet("%xt%musictrack%canliketrack%-1%1%100001%"),
    )
    assert isinstance(like, CanLikeTrackBody)
    assert like.owner_id == 1


def test_musictrack_packets_encode() -> None:
    assert GetMyMusicTracksPacket().encode() == "%xt%getmymusictracks%-1%0%%"
    assert GetMyMusicTracksPacket(
        track_count=1,
        tracks="100001|Beat|0|0",
        room_id=1,
    ).encode() == "%xt%getmymusictracks%1%1%100001|Beat|0|0%"
    assert SaveMyMusicTrackPacket(track_id=3).encode() == "%xt%savemymusictrack%-1%3%"
    assert ShareMyMusicTrackPacket().encode() == "%xt%sharemymusictrack%-1%1%"
    assert DeleteTrackPacket().encode() == "%xt%deletetrack%-1%1%"
    assert CanLikeTrackPacket(track_id=3, allowed=1).encode() == (
        "%xt%canliketrack%-1%3%1%"
    )
    assert LikeTrackPacket(owner_id=1, track_id=3, likes=2, room_id=6).encode() == (
        "%xt%liketrack%6%1%3%2%"
    )
    assert BroadcastingMusicTracksPacket().encode() == (
        "%xt%broadcastingmusictracks%-1%0%-1%%"
    )
    assert GetLikeCountForTrackPacket(
        owner_id=1,
        track_wire_id="100001",
        likes=4,
    ).encode() == "%xt%getlikecountfortrack%-1%1%100001%4%"


def test_musictrack_router_mounts_on_world_router() -> None:
    router = build_world_router()
    assert musictrack_router.prefix is XtCategory.MUSIC_TRACK
    keys = {key for (_phase, key) in router._handlers}  # noqa: SLF001
    assert "musictrack#getmymusictracks" in keys
    assert "musictrack#getsharedmusictracks" in keys
    assert "musictrack#loadmusictrack" in keys
    assert "musictrack#savemymusictrack" in keys
    assert "musictrack#refreshmytracklikes" in keys
    assert "musictrack#sharemymusictrack" in keys
    assert "musictrack#deletetrack" in keys
    assert "musictrack#canliketrack" in keys
    assert "musictrack#liketrack" in keys
    assert "musictrack#broadcastingmusictracks" in keys
    assert "m#sm" in keys  # chat remains under m#


@pytest.mark.asyncio
async def test_sound_studio_surface_as2_as3() -> None:
    for capability in (Capability.AS2, Capability.AS3):
        engine = _engine()
        player = _player(1, capability=capability)
        session = memory_session(f"s-{capability.value}", player)
        await engine.attach_session(session, player)
        session.phase = ConnectionPhase.WORLD
        router = build_world_router()
        deps = HandlerDeps().bind(session, engine)

        ok = await router.dispatch(
            ConnectionPhase.WORLD,
            decode_packet("%xt%musictrack%savemymusictrack%-1%Beat%patA%hashA%"),
            deps,
            session=session,
        )
        assert ok
        assert session.outbound[-1] == SaveMyMusicTrackPacket(track_id=1).encode()

        session.outbound.clear()
        ok = await router.dispatch(
            ConnectionPhase.WORLD,
            decode_packet("%xt%musictrack%getmymusictracks%-1%"),
            deps,
            session=session,
        )
        assert ok
        assert session.outbound[-1] == GetMyMusicTracksPacket(
            track_count=1,
            tracks="100001|Beat|0|0",
        ).encode()

        session.outbound.clear()
        ok = await router.dispatch(
            ConnectionPhase.WORLD,
            decode_packet("%xt%musictrack%sharemymusictrack%-1%100001%1%"),
            deps,
            session=session,
        )
        assert ok
        assert session.outbound[-1] == ShareMyMusicTrackPacket().encode()

        session.outbound.clear()
        ok = await router.dispatch(
            ConnectionPhase.WORLD,
            decode_packet("%xt%musictrack%loadmusictrack%-1%1%100001%"),
            deps,
            session=session,
        )
        assert ok
        assert engine.music is not None
        checksum = engine.music.pattern_checksum("patA")
        assert session.outbound[-1] == LoadMusicTrackPacket(
            track_id=1,
            name="Beat",
            sharing=1,
            pattern="patA",
            pattern_hash=checksum,
            likes=0,
        ).encode()

        session.outbound.clear()
        ok = await router.dispatch(
            ConnectionPhase.WORLD,
            decode_packet("%xt%musictrack%getsharedmusictracks%-1%"),
            deps,
            session=session,
        )
        assert ok
        assert session.outbound[-1] == GetSharedMusicTracksPacket(
            track_count=1,
            tracks="1|p1|100001|0",
        ).encode()

        session.outbound.clear()
        ok = await router.dispatch(
            ConnectionPhase.WORLD,
            decode_packet("%xt%musictrack%broadcastingmusictracks%-1%"),
            deps,
            session=session,
        )
        assert ok
        assert session.outbound[-1] == BroadcastingMusicTracksPacket(
            track_count=1,
            playlist_position=1,
            tracks="1|p1|1|100001|0",
        ).encode()

        session.outbound.clear()
        ok = await router.dispatch(
            ConnectionPhase.WORLD,
            decode_packet("%xt%musictrack%canliketrack%-1%1%100001%"),
            deps,
            session=session,
        )
        assert ok
        assert session.outbound[-1] == CanLikeTrackPacket(
            track_id=1,
            allowed=1,
        ).encode()

        # Like as a second penguin so daily self-like still exercises broadcast path.
        liker = _player(2, capability=capability)
        like_session = memory_session(f"like-{capability.value}", liker)
        await engine.attach_session(like_session, liker)
        like_session.phase = ConnectionPhase.WORLD
        like_deps = HandlerDeps().bind(like_session, engine)
        ok = await router.dispatch(
            ConnectionPhase.WORLD,
            decode_packet("%xt%musictrack%liketrack%-1%1%100001%"),
            like_deps,
            session=like_session,
        )
        assert ok
        assert like_session.outbound[-1] == LikeTrackPacket(
            owner_id=1,
            track_id=1,
            likes=1,
        ).encode()

        session.outbound.clear()
        ok = await router.dispatch(
            ConnectionPhase.WORLD,
            decode_packet("%xt%musictrack%refreshmytracklikes%-1%"),
            deps,
            session=session,
        )
        assert ok
        assert session.outbound[-1] == GetLikeCountForTrackPacket(
            owner_id=1,
            track_wire_id=track_wire_id(1),
            likes=1,
        ).encode()

        session.outbound.clear()
        ok = await router.dispatch(
            ConnectionPhase.WORLD,
            decode_packet("%xt%musictrack%deletetrack%-1%100001%"),
            deps,
            session=session,
        )
        assert ok
        assert session.outbound[-1] == DeleteTrackPacket().encode()


@pytest.mark.asyncio
async def test_empty_lists_and_unknown_load() -> None:
    engine = _engine()
    player = _player(1, capability=Capability.AS3)
    session = memory_session("s-empty", player)
    await engine.attach_session(session, player)
    session.phase = ConnectionPhase.WORLD
    router = build_world_router()
    deps = HandlerDeps().bind(session, engine)

    ok = await router.dispatch(
        ConnectionPhase.WORLD,
        decode_packet("%xt%musictrack%getmymusictracks%-1%"),
        deps,
        session=session,
    )
    assert ok
    assert session.outbound[-1] == GetMyMusicTracksPacket().encode()

    session.outbound.clear()
    ok = await router.dispatch(
        ConnectionPhase.WORLD,
        decode_packet("%xt%musictrack%broadcastingmusictracks%-1%"),
        deps,
        session=session,
    )
    assert ok
    assert session.outbound[-1] == BroadcastingMusicTracksPacket().encode()

    session.outbound.clear()
    ok = await router.dispatch(
        ConnectionPhase.WORLD,
        decode_packet("%xt%musictrack%loadmusictrack%-1%1%100099%"),
        deps,
        session=session,
    )
    assert ok
    assert session.outbound == []
