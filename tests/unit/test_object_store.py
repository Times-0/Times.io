"""Object/blob store ports + music pattern archive."""

from __future__ import annotations

from pathlib import Path

import pytest
from pydantic import ValidationError

from timesio.domain.music import MemoryMusicTrackStore, MusicTrackService
from timesio.domain.object_store import (
    MUSIC_PATTERN_CONTENT_TYPE,
    LocalFilesystemObjectStore,
    MemoryObjectStore,
    MusicPatternBlobService,
    ObjectPutRequest,
    content_etag,
    music_pattern_blob_key,
    normalize_object_key,
)
from timesio.domain.world import WorldEngine
from timesio.enums import ObjectStoreBackend


def test_normalize_object_key_rejects_traversal() -> None:
    assert normalize_object_key("music/patterns/1/2") == "music/patterns/1/2"
    with pytest.raises(ValueError):
        normalize_object_key("../etc/passwd")
    with pytest.raises(ValueError):
        normalize_object_key("a//b")
    with pytest.raises(ValidationError):
        ObjectPutRequest(key="..", body=b"x")


@pytest.mark.asyncio
async def test_memory_object_store_round_trip() -> None:
    store = MemoryObjectStore()
    assert store.backend is ObjectStoreBackend.MEMORY
    body = b"0,FFFF|64"
    stat = await store.put(
        ObjectPutRequest(
            key="music/patterns/9/1",
            body=body,
            content_type=MUSIC_PATTERN_CONTENT_TYPE,
            metadata={"owner_id": "9"},
        )
    )
    assert stat.size == len(body)
    assert stat.etag == content_etag(body)
    assert await store.exists("music/patterns/9/1") is True
    got = await store.get("music/patterns/9/1")
    assert got is not None
    assert got.body == body
    assert got.content_type == MUSIC_PATTERN_CONTENT_TYPE
    assert got.metadata["owner_id"] == "9"
    head = await store.head("music/patterns/9/1")
    assert head is not None and head.etag == stat.etag
    assert await store.delete("music/patterns/9/1") is True
    assert await store.get("music/patterns/9/1") is None


@pytest.mark.asyncio
async def test_local_filesystem_object_store(tmp_path: Path) -> None:
    store = LocalFilesystemObjectStore(root=tmp_path / "blobs")
    assert store.backend is ObjectStoreBackend.LOCAL_FS
    await store.put(ObjectPutRequest(key="a/b.bin", body=b"hello", metadata={"k": "v"}))
    got = await store.get("a/b.bin")
    assert got is not None
    assert got.body == b"hello"
    assert got.metadata["k"] == "v"
    assert (tmp_path / "blobs" / "a" / "b.bin").is_file()
    assert await store.delete("a/b.bin") is True
    assert await store.exists("a/b.bin") is False


@pytest.mark.asyncio
async def test_music_pattern_blob_service_and_mirror() -> None:
    blobs = MemoryObjectStore()
    archive = MusicPatternBlobService(store=blobs)
    assert music_pattern_blob_key(3, 7) == "music/patterns/3/7"
    await archive.put_pattern(3, 7, "pat|1")
    assert await archive.get_pattern(3, 7) == "pat|1"

    service = MusicTrackService(
        store=MemoryMusicTrackStore(),
        blobs=blobs,
        mirror_patterns_to_blobs=True,
    )
    track = await service.save(3, "Song", "0,FFFF|10", "hash")
    assert await archive.get_pattern(3, track.track_id) == "0,FFFF|10"
    assert await service.delete(3, track.track_id) is True
    assert await archive.get_pattern(3, track.track_id) is None


@pytest.mark.asyncio
async def test_world_engine_binds_memory_object_store() -> None:
    engine = WorldEngine(world_id="1", capacity=10)
    assert engine.object_store is not None
    assert engine.object_store.backend is ObjectStoreBackend.MEMORY
    assert engine.music is not None
    assert engine.music.blobs is engine.object_store
    assert engine.rooms.get_by_ext(120) is not None
    assert engine.rooms.get_by_ext(898) is not None
