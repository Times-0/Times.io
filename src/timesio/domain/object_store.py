"""Object / blob store ports for Sound Studio patterns and large assets.

MVP music tracks keep pattern text in Postgres. This module freezes a typed
object-store boundary (memory + local filesystem) so S3-compatible adapters can
swap in later without rewriting music services. No cloud credentials, no boto3.
"""

from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Protocol

from pydantic import BaseModel, ConfigDict, Field, field_validator

from timesio.enums import ObjectStoreBackend
from timesio.errors import DomainError

MUSIC_PATTERN_CONTENT_TYPE = "text/x-timesio-music-pattern"
MUSIC_PATTERN_KEY_PREFIX = "music/patterns/"

_KEY_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._/-]{0,510}$")


class ObjectStoreError(DomainError):
    """Object-store domain failure (stubs never talk to a cloud bucket)."""


class ObjectPutRequest(BaseModel):
    """Boundary DTO for putting a blob."""

    model_config = ConfigDict(frozen=True)

    key: str = Field(min_length=1, max_length=512)
    body: bytes
    content_type: str = Field(default="application/octet-stream", max_length=128)
    metadata: dict[str, str] = Field(default_factory=dict)

    @field_validator("key")
    @classmethod
    def _validate_key(cls, value: str) -> str:
        return normalize_object_key(value)


class ObjectStat(BaseModel):
    """Metadata for a stored object (no body)."""

    model_config = ConfigDict(frozen=True)

    key: str
    size: int = Field(ge=0)
    content_type: str
    etag: str
    metadata: dict[str, str] = Field(default_factory=dict)
    backend: ObjectStoreBackend = ObjectStoreBackend.MEMORY


class ObjectGetResult(BaseModel):
    """Retrieved object body + metadata."""

    model_config = ConfigDict(frozen=True)

    key: str
    body: bytes
    content_type: str
    etag: str
    metadata: dict[str, str] = Field(default_factory=dict)
    backend: ObjectStoreBackend = ObjectStoreBackend.MEMORY


def normalize_object_key(key: str) -> str:
    """Reject path traversal and empty segments; keep keys relative and stable."""
    text = key.strip().lstrip("/")
    if not text or ".." in text.split("/") or "//" in text:
        raise ValueError("invalid object key")
    if not _KEY_RE.match(text):
        raise ValueError("invalid object key characters")
    return text


def music_pattern_blob_key(owner_id: int, track_id: int) -> str:
    """Stable key for a Sound Studio pattern blob."""
    if owner_id < 1 or track_id < 1:
        raise ObjectStoreError("invalid owner/track id for pattern blob key")
    return f"{MUSIC_PATTERN_KEY_PREFIX}{owner_id}/{track_id}"


def content_etag(body: bytes) -> str:
    """Deterministic content hash used as a stub ETag."""
    return hashlib.sha256(body).hexdigest()


class ObjectStorePort(Protocol):
    """Port for deferred object/blob storage (no live cloud I/O required)."""

    @property
    def backend(self) -> ObjectStoreBackend: ...

    async def put(self, request: ObjectPutRequest) -> ObjectStat: ...

    async def get(self, key: str) -> ObjectGetResult | None: ...

    async def head(self, key: str) -> ObjectStat | None: ...

    async def delete(self, key: str) -> bool: ...

    async def exists(self, key: str) -> bool: ...


@dataclass
class _MemoryObject:
    body: bytes
    content_type: str
    etag: str
    metadata: dict[str, str]


@dataclass
class MemoryObjectStore:
    """Process-local blob map — unit tests and stub gateways."""

    backend: ObjectStoreBackend = field(default=ObjectStoreBackend.MEMORY, init=False)
    objects: dict[str, _MemoryObject] = field(default_factory=dict)

    async def put(self, request: ObjectPutRequest) -> ObjectStat:
        key = normalize_object_key(request.key)
        etag = content_etag(request.body)
        self.objects[key] = _MemoryObject(
            body=request.body,
            content_type=request.content_type,
            etag=etag,
            metadata=dict(request.metadata),
        )
        return ObjectStat(
            key=key,
            size=len(request.body),
            content_type=request.content_type,
            etag=etag,
            metadata=dict(request.metadata),
            backend=self.backend,
        )

    async def get(self, key: str) -> ObjectGetResult | None:
        key = normalize_object_key(key)
        row = self.objects.get(key)
        if row is None:
            return None
        return ObjectGetResult(
            key=key,
            body=row.body,
            content_type=row.content_type,
            etag=row.etag,
            metadata=dict(row.metadata),
            backend=self.backend,
        )

    async def head(self, key: str) -> ObjectStat | None:
        key = normalize_object_key(key)
        row = self.objects.get(key)
        if row is None:
            return None
        return ObjectStat(
            key=key,
            size=len(row.body),
            content_type=row.content_type,
            etag=row.etag,
            metadata=dict(row.metadata),
            backend=self.backend,
        )

    async def delete(self, key: str) -> bool:
        key = normalize_object_key(key)
        return self.objects.pop(key, None) is not None

    async def exists(self, key: str) -> bool:
        return await self.head(key) is not None


@dataclass
class LocalFilesystemObjectStore:
    """Filesystem adapter under a root directory (no cloud credentials).

    Layout: ``{root}/{key}`` with a sibling ``{key}.meta`` JSON-ish sidecar for
    content-type / metadata. Rejects keys that escape ``root``.
    """

    root: Path
    backend: ObjectStoreBackend = field(default=ObjectStoreBackend.LOCAL_FS, init=False)

    def __post_init__(self) -> None:
        self.root = Path(self.root).resolve()
        self.root.mkdir(parents=True, exist_ok=True)

    def _path_for(self, key: str) -> Path:
        key = normalize_object_key(key)
        path = (self.root / key).resolve()
        if path != self.root and self.root not in path.parents:
            raise ObjectStoreError("object key escapes store root")
        return path

    def _meta_path(self, data_path: Path) -> Path:
        return data_path.with_name(data_path.name + ".meta")

    async def put(self, request: ObjectPutRequest) -> ObjectStat:
        path = self._path_for(request.key)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(request.body)
        etag = content_etag(request.body)
        meta_lines = [
            f"content_type={request.content_type}",
            f"etag={etag}",
        ]
        for mk, mv in sorted(request.metadata.items()):
            meta_lines.append(f"meta.{mk}={mv}")
        self._meta_path(path).write_text("\n".join(meta_lines) + "\n", encoding="utf-8")
        return ObjectStat(
            key=normalize_object_key(request.key),
            size=len(request.body),
            content_type=request.content_type,
            etag=etag,
            metadata=dict(request.metadata),
            backend=self.backend,
        )

    def _read_meta(self, data_path: Path) -> tuple[str, str, dict[str, str]]:
        meta_path = self._meta_path(data_path)
        content_type = "application/octet-stream"
        etag = content_etag(data_path.read_bytes()) if data_path.is_file() else ""
        metadata: dict[str, str] = {}
        if meta_path.is_file():
            for line in meta_path.read_text(encoding="utf-8").splitlines():
                if line.startswith("content_type="):
                    content_type = line.removeprefix("content_type=")
                elif line.startswith("etag="):
                    etag = line.removeprefix("etag=")
                elif line.startswith("meta."):
                    rest = line.removeprefix("meta.")
                    if "=" in rest:
                        mk, mv = rest.split("=", 1)
                        metadata[mk] = mv
        return content_type, etag, metadata

    async def get(self, key: str) -> ObjectGetResult | None:
        path = self._path_for(key)
        if not path.is_file():
            return None
        body = path.read_bytes()
        content_type, etag, metadata = self._read_meta(path)
        return ObjectGetResult(
            key=normalize_object_key(key),
            body=body,
            content_type=content_type,
            etag=etag,
            metadata=metadata,
            backend=self.backend,
        )

    async def head(self, key: str) -> ObjectStat | None:
        got = await self.get(key)
        if got is None:
            return None
        return ObjectStat(
            key=got.key,
            size=len(got.body),
            content_type=got.content_type,
            etag=got.etag,
            metadata=got.metadata,
            backend=self.backend,
        )

    async def delete(self, key: str) -> bool:
        path = self._path_for(key)
        if not path.is_file():
            return False
        path.unlink()
        meta = self._meta_path(path)
        if meta.is_file():
            meta.unlink()
        return True

    async def exists(self, key: str) -> bool:
        return await self.head(key) is not None


@dataclass
class MusicPatternBlobService:
    """Optional Sound Studio pattern mirror onto an :class:`ObjectStorePort`."""

    store: ObjectStorePort

    async def put_pattern(
        self,
        owner_id: int,
        track_id: int,
        pattern: str,
    ) -> ObjectStat:
        body = pattern.encode("utf-8")
        return await self.store.put(
            ObjectPutRequest(
                key=music_pattern_blob_key(owner_id, track_id),
                body=body,
                content_type=MUSIC_PATTERN_CONTENT_TYPE,
                metadata={
                    "owner_id": str(owner_id),
                    "track_id": str(track_id),
                },
            )
        )

    async def get_pattern(self, owner_id: int, track_id: int) -> str | None:
        got = await self.store.get(music_pattern_blob_key(owner_id, track_id))
        if got is None:
            return None
        return got.body.decode("utf-8")

    async def delete_pattern(self, owner_id: int, track_id: int) -> bool:
        return await self.store.delete(music_pattern_blob_key(owner_id, track_id))


__all__ = [
    "MUSIC_PATTERN_CONTENT_TYPE",
    "MUSIC_PATTERN_KEY_PREFIX",
    "LocalFilesystemObjectStore",
    "MemoryObjectStore",
    "MusicPatternBlobService",
    "ObjectGetResult",
    "ObjectPutRequest",
    "ObjectStat",
    "ObjectStoreError",
    "ObjectStorePort",
    "content_etag",
    "music_pattern_blob_key",
    "normalize_object_key",
]
