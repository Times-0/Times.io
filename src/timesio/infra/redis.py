"""Redis hot-plane interfaces (presence, confirm tokens, pub/sub)."""

from __future__ import annotations

from typing import Protocol

from redis.asyncio import Redis


class RedisPort(Protocol):
    """Minimal Redis surface for domain façades; tests use :class:`FakeRedis`."""

    async def get(self, key: str) -> bytes | None: ...

    async def set(
        self,
        key: str,
        value: bytes | str,
        *,
        ex: int | None = None,
        nx: bool = False,
    ) -> bool | None: ...

    async def delete(self, *keys: str) -> int: ...

    async def aclose(self) -> None: ...


def create_redis(url: str) -> Redis:
    """Factory for redis.asyncio clients."""
    return Redis.from_url(url, decode_responses=False)


class FakeRedis:
    """Process-local Redis stand-in for unit/integration tests without a broker."""

    def __init__(self) -> None:
        self._store: dict[str, bytes] = {}

    async def get(self, key: str) -> bytes | None:
        return self._store.get(key)

    async def set(
        self,
        key: str,
        value: bytes | str,
        *,
        ex: int | None = None,
        nx: bool = False,
    ) -> bool | None:
        del ex  # TTL ignored in fake; presence TTL is a later concern
        raw = value.encode() if isinstance(value, str) else value
        if nx and key in self._store:
            return False
        self._store[key] = raw
        return True

    async def delete(self, *keys: str) -> int:
        removed = 0
        for key in keys:
            if self._store.pop(key, None) is not None:
                removed += 1
        return removed

    async def aclose(self) -> None:
        self._store.clear()
