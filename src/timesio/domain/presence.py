"""Presence façade over Redis (online locks, confirm tokens, world population)."""

from __future__ import annotations

from dataclasses import dataclass

from timesio.enums import Capability, RedisKeyPrefix
from timesio.infra.redis import RedisPort

_CONFIRM_SEP = ":"


@dataclass
class PresenceService:
    redis: RedisPort
    world_id: str
    online_ttl_seconds: int = 120
    confirm_ttl_seconds: int = 900

    def _online_key(self, penguin_id: int) -> str:
        return f"{RedisKeyPrefix.ONLINE.value}:{penguin_id}"

    def _confirm_key(self, penguin_id: int) -> str:
        return f"{RedisKeyPrefix.CONFIRM.value}:{penguin_id}"

    def _users_key(self) -> str:
        return f"{RedisKeyPrefix.USERS.value}:{self.world_id}"

    async def set_online(self, penguin_id: int, place: str = "") -> bool:
        """Acquire single-session lock. Returns False if already online."""
        ok = await self.redis.set(
            self._online_key(penguin_id),
            place or self.world_id,
            ex=self.online_ttl_seconds,
            nx=True,
        )
        return bool(ok)

    async def clear_online(self, penguin_id: int) -> None:
        await self.redis.delete(self._online_key(penguin_id))

    async def get_place(self, penguin_id: int) -> str | None:
        """Return the online key value (world id or place), or ``None`` if offline."""
        raw = await self.redis.get(self._online_key(penguin_id))
        if raw is None:
            return None
        return raw.decode() if isinstance(raw, bytes) else str(raw)

    async def is_online(self, penguin_id: int) -> bool:
        return await self.get_place(penguin_id) is not None

    async def member_of_world(self, penguin_id: int, world_id: str) -> bool:
        """True when ``penguin_id`` is in ``users:{worldId}``."""
        members = await self.redis.smembers(f"{RedisKeyPrefix.USERS.value}:{world_id}")
        needle = str(penguin_id).encode()
        return any((m if isinstance(m, bytes) else str(m).encode()) == needle for m in members)

    async def mint_confirm(
        self,
        penguin_id: int,
        token: str,
        *,
        capability: Capability = Capability.AS3,
    ) -> None:
        payload = f"{token}{_CONFIRM_SEP}{capability.value}"
        await self.redis.set(
            self._confirm_key(penguin_id),
            payload,
            ex=self.confirm_ttl_seconds,
            nx=False,
        )

    async def consume_confirm(self, penguin_id: int, token: str) -> Capability | None:
        """Single-use confirm consume. Returns capability on match, else ``None``."""
        key = self._confirm_key(penguin_id)
        current = await self.redis.get(key)
        if current is None:
            return None
        raw = current.decode() if isinstance(current, bytes) else str(current)
        stored_token, sep, capability_raw = raw.partition(_CONFIRM_SEP)
        if not sep or stored_token != token:
            return None
        try:
            capability = Capability(capability_raw)
        except ValueError:
            return None
        await self.redis.delete(key)
        return capability

    async def join_world(self, penguin_id: int) -> bool:
        """Online lock + ``users:{worldId}`` membership. False if already online."""
        if not await self.set_online(penguin_id, place=self.world_id):
            return False
        await self.redis.sadd(self._users_key(), str(penguin_id))
        return True

    async def leave_world(self, penguin_id: int) -> None:
        await self.clear_online(penguin_id)
        await self.redis.srem(self._users_key(), str(penguin_id))

    async def set_place(self, penguin_id: int, place: str) -> None:
        """Refresh online key value to current place (room ext / name)."""
        await self.redis.set(
            self._online_key(penguin_id),
            place,
            ex=self.online_ttl_seconds,
            nx=False,
        )

    async def redis_population(self) -> int:
        return await self.redis.scard(self._users_key())

    async def reconcile_population(self, local_penguin_ids: set[int]) -> int:
        """Align Redis ``users:{worldId}`` with in-process membership; return Redis size."""
        key = self._users_key()
        remote = {
            int(m.decode() if isinstance(m, bytes) else m) for m in await self.redis.smembers(key)
        }
        for stale in remote - local_penguin_ids:
            await self.redis.srem(key, str(stale))
        for missing in local_penguin_ids - remote:
            await self.redis.sadd(key, str(missing))
        return await self.redis.scard(key)
