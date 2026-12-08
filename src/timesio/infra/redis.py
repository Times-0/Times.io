"""Redis hot-plane interfaces (presence, confirm tokens, pub/sub, population)."""

from __future__ import annotations

import builtins
from collections.abc import Mapping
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

    async def sadd(self, key: str, *members: str) -> int: ...

    async def srem(self, key: str, *members: str) -> int: ...

    async def scard(self, key: str) -> int: ...

    async def smembers(self, key: str) -> builtins.set[bytes]: ...

    async def incr(self, key: str) -> int: ...

    async def expire(self, key: str, seconds: int) -> bool: ...

    async def hset(
        self,
        key: str,
        mapping: Mapping[str, str | bytes | int],
    ) -> int: ...

    async def hget(self, key: str, field: str) -> bytes | None: ...

    async def hgetall(self, key: str) -> dict[bytes, bytes]: ...

    async def zadd(self, key: str, mapping: Mapping[str, float | int]) -> int: ...

    async def zremrangebyscore(
        self,
        key: str,
        min_score: float | int | str,
        max_score: float | int | str,
    ) -> int: ...

    async def zcard(self, key: str) -> int: ...

    async def aclose(self) -> None: ...


def create_redis(url: str) -> Redis:
    """Factory for redis.asyncio clients."""
    return Redis.from_url(url, decode_responses=False)


def _as_bytes(value: str | bytes | int) -> bytes:
    if isinstance(value, bytes):
        return value
    if isinstance(value, int):
        return str(value).encode()
    return value.encode()


class FakeRedis:
    """Process-local Redis stand-in for unit/integration tests without a broker."""

    def __init__(self) -> None:
        self._store: dict[str, bytes] = {}
        self._sets: dict[str, builtins.set[bytes]] = {}
        self._hashes: dict[str, dict[bytes, bytes]] = {}
        self._zsets: dict[str, dict[bytes, float]] = {}
        self._ttls: dict[str, int] = {}
        self.fail_next: Exception | None = None

    def _maybe_fail(self) -> None:
        """Test hook: raise once when :attr:`fail_next` is set."""
        exc = self.fail_next
        if exc is not None:
            self.fail_next = None
            raise exc

    async def get(self, key: str) -> bytes | None:
        self._maybe_fail()
        return self._store.get(key)

    async def set(
        self,
        key: str,
        value: bytes | str,
        *,
        ex: int | None = None,
        nx: bool = False,
    ) -> bool | None:
        self._maybe_fail()
        raw = value.encode() if isinstance(value, str) else value
        if nx and key in self._store:
            return False
        self._store[key] = raw
        if ex is not None:
            self._ttls[key] = ex
        return True

    async def delete(self, *keys: str) -> int:
        self._maybe_fail()
        removed = 0
        for key in keys:
            if self._store.pop(key, None) is not None:
                removed += 1
            if self._sets.pop(key, None) is not None:
                removed += 1
            if self._hashes.pop(key, None) is not None:
                removed += 1
            if self._zsets.pop(key, None) is not None:
                removed += 1
            self._ttls.pop(key, None)
        return removed

    async def sadd(self, key: str, *members: str) -> int:
        self._maybe_fail()
        bucket = self._sets.setdefault(key, set())
        added = 0
        for member in members:
            raw = member.encode() if isinstance(member, str) else member
            if raw not in bucket:
                bucket.add(raw)
                added += 1
        return added

    async def srem(self, key: str, *members: str) -> int:
        self._maybe_fail()
        bucket = self._sets.get(key)
        if not bucket:
            return 0
        removed = 0
        for member in members:
            raw = member.encode() if isinstance(member, str) else member
            if raw in bucket:
                bucket.remove(raw)
                removed += 1
        if not bucket:
            self._sets.pop(key, None)
        return removed

    async def scard(self, key: str) -> int:
        self._maybe_fail()
        return len(self._sets.get(key, set()))

    async def smembers(self, key: str) -> builtins.set[bytes]:
        self._maybe_fail()
        return builtins.set(self._sets.get(key, builtins.set()))

    async def incr(self, key: str) -> int:
        self._maybe_fail()
        raw = self._store.get(key)
        current = int(raw.decode()) if raw is not None else 0
        current += 1
        self._store[key] = str(current).encode()
        return current

    async def expire(self, key: str, seconds: int) -> bool:
        self._maybe_fail()
        if (
            key not in self._store
            and key not in self._sets
            and key not in self._hashes
            and key not in self._zsets
        ):
            return False
        self._ttls[key] = seconds
        return True

    async def hset(
        self,
        key: str,
        mapping: Mapping[str, str | bytes | int],
    ) -> int:
        self._maybe_fail()
        bucket = self._hashes.setdefault(key, {})
        added = 0
        for field, value in mapping.items():
            field_raw = field.encode() if isinstance(field, str) else field
            if field_raw not in bucket:
                added += 1
            bucket[field_raw] = _as_bytes(value)
        return added

    async def hget(self, key: str, field: str) -> bytes | None:
        self._maybe_fail()
        bucket = self._hashes.get(key)
        if not bucket:
            return None
        field_raw = field.encode() if isinstance(field, str) else field
        return bucket.get(field_raw)

    async def hgetall(self, key: str) -> dict[bytes, bytes]:
        self._maybe_fail()
        return dict(self._hashes.get(key, {}))

    async def zadd(self, key: str, mapping: Mapping[str, float | int]) -> int:
        self._maybe_fail()
        bucket = self._zsets.setdefault(key, {})
        added = 0
        for member, score in mapping.items():
            raw = member.encode() if isinstance(member, str) else member
            if raw not in bucket:
                added += 1
            bucket[raw] = float(score)
        return added

    async def zremrangebyscore(
        self,
        key: str,
        min_score: float | int | str,
        max_score: float | int | str,
    ) -> int:
        self._maybe_fail()
        bucket = self._zsets.get(key)
        if not bucket:
            return 0
        low = float("-inf") if min_score == "-inf" else float(min_score)
        high = float("inf") if max_score == "+inf" else float(max_score)
        doomed = [member for member, score in bucket.items() if low <= score <= high]
        for member in doomed:
            del bucket[member]
        if not bucket:
            self._zsets.pop(key, None)
        return len(doomed)

    async def zcard(self, key: str) -> int:
        self._maybe_fail()
        return len(self._zsets.get(key, {}))

    async def aclose(self) -> None:
        self._store.clear()
        self._sets.clear()
        self._hashes.clear()
        self._zsets.clear()
        self._ttls.clear()
        self.fail_next = None
