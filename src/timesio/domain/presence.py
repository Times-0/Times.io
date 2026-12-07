"""Presence façade over Redis (online locks, confirm tokens)."""

from __future__ import annotations

from dataclasses import dataclass

from timesio.infra.redis import RedisPort


@dataclass
class PresenceService:
    redis: RedisPort
    world_id: str
    online_ttl_seconds: int = 120
    confirm_ttl_seconds: int = 900

    def _online_key(self, penguin_id: int) -> str:
        return f"online:{penguin_id}"

    def _confirm_key(self, penguin_id: int) -> str:
        return f"conf:{penguin_id}"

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

    async def mint_confirm(self, penguin_id: int, token: str) -> None:
        await self.redis.set(
            self._confirm_key(penguin_id),
            token,
            ex=self.confirm_ttl_seconds,
            nx=False,
        )

    async def consume_confirm(self, penguin_id: int, token: str) -> bool:
        key = self._confirm_key(penguin_id)
        current = await self.redis.get(key)
        if current is None:
            return False
        raw = current.decode() if isinstance(current, bytes) else str(current)
        if raw != token:
            return False
        await self.redis.delete(key)
        return True
