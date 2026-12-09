"""Music-track category (`musictrack#`) — Sound Studio XT + Dance Club broadcast.

Holds shared category body types and re-exports the public surface.
Per-opcode handlers register from sibling modules.

Opcode discovery (clean-room; no GPL Timeline copy):
MIT Houdini ``XTPacket('musictrack', …)`` + ProtocolCP / Club Penguin Protocol
wiki Music Track Handlers. Wire category is long-form ``musictrack`` — not
``m#`` (chat). Houdini gated Vanilla; Times.io serves AS2 + AS3.
"""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field

from timesio.protocol.handlers.musictrack.router import musictrack_router


class LoadMusicTrackBody(BaseModel):
    """``musictrack#loadmusictrack`` args: owner id + ``10000{id}`` wire token."""

    model_config = ConfigDict(frozen=True)

    owner_id: int = Field(ge=1)
    track_wire_id: str = Field(min_length=1)


class SaveMyMusicTrackBody(BaseModel):
    """``musictrack#savemymusictrack`` args: name, pattern, client checksum."""

    model_config = ConfigDict(frozen=True)

    name: str = Field(min_length=1)
    pattern: str = Field(min_length=1)
    pattern_hash: str = Field(min_length=1)


class ShareMyMusicTrackBody(BaseModel):
    """``musictrack#sharemymusictrack`` args: wire track id + share flag."""

    model_config = ConfigDict(frozen=True)

    track_wire_id: str = Field(min_length=1)
    sharing: int = Field(ge=0, le=1)


class DeleteTrackBody(BaseModel):
    """``musictrack#deletetrack`` args: ``10000{id}`` wire token."""

    model_config = ConfigDict(frozen=True)

    track_wire_id: str = Field(min_length=1)


class CanLikeTrackBody(BaseModel):
    """``musictrack#canliketrack`` / ``liketrack`` args: owner + wire track id."""

    model_config = ConfigDict(frozen=True)

    owner_id: int = Field(ge=1)
    track_wire_id: str = Field(min_length=1)


# Handlers import bodies from this package; load them after bodies are defined.
from timesio.protocol.handlers.musictrack.broadcast import (  # noqa: E402
    broadcasting_music_tracks,
)
from timesio.protocol.handlers.musictrack.like import (  # noqa: E402
    can_like_track,
    like_track,
    refresh_my_track_likes,
)
from timesio.protocol.handlers.musictrack.list_tracks import (  # noqa: E402
    get_my_music_tracks,
    get_shared_music_tracks,
)
from timesio.protocol.handlers.musictrack.load import load_music_track  # noqa: E402
from timesio.protocol.handlers.musictrack.save import save_my_music_track  # noqa: E402
from timesio.protocol.handlers.musictrack.share import (  # noqa: E402
    delete_track,
    share_my_music_track,
)

__all__ = [
    "CanLikeTrackBody",
    "DeleteTrackBody",
    "LoadMusicTrackBody",
    "SaveMyMusicTrackBody",
    "ShareMyMusicTrackBody",
    "broadcasting_music_tracks",
    "can_like_track",
    "delete_track",
    "get_my_music_tracks",
    "get_shared_music_tracks",
    "like_track",
    "load_music_track",
    "musictrack_router",
    "refresh_my_track_likes",
    "save_my_music_track",
    "share_my_music_track",
]
