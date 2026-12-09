"""Sound Studio music-track domain stubs."""

from __future__ import annotations

import pytest

from timesio.domain.music import (
    MAX_TRACKS_PER_PENGUIN,
    MemoryMusicTrackStore,
    MusicTrackError,
    MusicTrackService,
    my_tracks_payload,
    parse_track_wire_id,
    stub_pattern_checksum,
    track_wire_id,
)
from timesio.errors import WireError


@pytest.mark.asyncio
async def test_save_list_share_like_delete() -> None:
    service = MusicTrackService(store=MemoryMusicTrackStore())
    track = await service.save(1, "Beat", "0,FFFF|10", "deadbeef")
    assert track.track_id == 1
    assert track_wire_id(track.track_id) == "100001"
    assert parse_track_wire_id("100001") == 1

    owned = await service.list_owned(1)
    assert len(owned) == 1
    assert my_tracks_payload(owned) == "100001|Beat|0|0"

    shared = await service.set_sharing(1, track.track_id, True)
    assert shared is not None and shared.sharing is True
    listed = await service.list_shared([1])
    assert len(listed) == 1

    assert await service.can_like(2, track.track_id) is True
    likes = await service.like(2, 1, track.track_id)
    assert likes == 1
    assert await service.can_like(2, track.track_id) is False
    assert await service.like(2, 1, track.track_id) is None

    loaded = await service.get(1, track.track_id)
    assert loaded is not None
    assert loaded.likes == 1
    assert stub_pattern_checksum(loaded.pattern) == service.pattern_checksum(loaded.pattern)

    assert await service.delete(1, track.track_id) is True
    assert await service.get(1, track.track_id) is None


@pytest.mark.asyncio
async def test_track_limit() -> None:
    service = MusicTrackService(store=MemoryMusicTrackStore())
    for i in range(MAX_TRACKS_PER_PENGUIN):
        await service.save(9, f"t{i}", f"pat{i}", "hash")
    with pytest.raises(MusicTrackError) as exc:
        await service.save(9, "overflow", "pat", "hash")
    assert exc.value.wire is WireError.MAX_QUANTITY


@pytest.mark.asyncio
async def test_invalid_save() -> None:
    service = MusicTrackService(store=MemoryMusicTrackStore())
    with pytest.raises(MusicTrackError):
        await service.save(1, "  ", "pat", "hash")
    with pytest.raises(MusicTrackError):
        await service.save(1, "ok", "", "hash")
