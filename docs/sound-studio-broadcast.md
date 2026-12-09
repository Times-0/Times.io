# Sound Studio blob port + Dance Club timed broadcast

**Status:** deferred-pipeline item #6 foundations (not a live S3 bucket)  
**Date:** 2026-12-08 (America/Los_Angeles)  
**Constraint:** Apache-2.0 clean-room — MIT Houdini `SoundStudio` / `music.py` contracts only (no Timeline GPL).

## What landed

### Object / blob store — `timesio.domain.object_store`

| Type | Role |
|------|------|
| `ObjectStorePort` | Port: `put` / `get` / `head` / `delete` / `exists` |
| `MemoryObjectStore` | Process-local map (`ObjectStoreBackend.MEMORY`) |
| `LocalFilesystemObjectStore` | Root-dir files + `.meta` sidecars (`LOCAL_FS`); no cloud creds |
| `ObjectPutRequest` / `ObjectStat` / `ObjectGetResult` | Pydantic boundary DTOs |
| `MusicPatternBlobService` | Optional pattern mirror under `music/patterns/{owner}/{track}` |
| Enum | `ObjectStoreBackend` (`memory` / `local_fs` / `s3`) |

Postgres remains the system of record for track rows. `MusicTrackService` may set `mirror_patterns_to_blobs=True` to copy pattern UTF-8 into the bound store after save (and delete on track delete). Default world wiring binds `MemoryObjectStore` but leaves mirroring **off**.

### Dance Club timed broadcast — `timesio.domain.dance_club`

| Type | Role |
|------|------|
| `DanceClubBroadcastService` | Playlist of **shared** tracks owned by Sound Studio (room **120**) occupants; rotate after pattern duration |
| `DanceClubPlaylistSnapshot` | Pydantic snapshot for tests / callers |
| `determine_song_length` | Hex duration tail → seconds (Houdini parity) |

`musictrack#broadcastingmusictracks` in room 120 starts the engine (fan-out via `BroadcastingMusicTracksPacket`). Outside the studio, the handler keeps the one-shot online-shared snapshot stub. Share toggle advances the playlist when the **current** track is unshared.

Builtin seed places now include Sound Studio (`120`) and the recording deck (`898`).

## Explicit non-goals

- No S3 / GCS / MinIO clients or credentials (`ObjectStoreBackend.S3` is reserved).
- No Alembic change — pattern text stays on `music_tracks.pattern`.
- No GPL Timeline `Music.py` / `Musics.py` bodies.
- No raw `%xt%…` f-strings in domain services.

## Swap path (later)

1. Keep `ObjectStorePort` signatures; add an S3 adapter (`ObjectStoreBackend.S3`).
2. Optionally enable `MusicTrackService.mirror_patterns_to_blobs` (or store blob keys only).
3. Keep `DanceClubBroadcastService` as the room-120 playlist authority.

## Tests

- `tests/unit/test_object_store.py`
- `tests/unit/test_dance_club.py`
- Existing `tests/unit/test_music_handlers.py` / `test_music_service.py` (broadcast + blob mirror)

## References

- [deferred-pipeline.md](./deferred-pipeline.md) item 6
- MIT Houdini `houdini/handlers/play/music.py` (`SoundStudio`)
- XT stubs [#41](https://github.com/Times-0/Times.io/pull/41)
