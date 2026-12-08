"""Multi-world Redis host:port registry (live routing + population)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol

from pydantic import BaseModel, ConfigDict, Field

from timesio.enums import RedisKeyPrefix
from timesio.infra.redis import RedisPort

_HASH_HOST = "host"
_HASH_PORT = "port"
_HASH_NAME = "name"
_HASH_CAPACITY = "capacity"
_HASH_POPULATION = "population"


class WorldInstance(BaseModel):
    """One live world process advertised for login routing."""

    model_config = ConfigDict(frozen=True)

    world_id: str = Field(min_length=1)
    host: str = Field(min_length=1)
    port: int = Field(ge=1, le=65535)
    name: str = ""
    population: int = Field(default=0, ge=0)
    capacity: int = Field(default=200, ge=1)


class WorldRegistry(Protocol):
    """Live multi-world registry (register / heartbeat / lookup)."""

    async def register(
        self,
        world_id: str,
        host: str,
        port: int,
        *,
        name: str = "",
        capacity: int = 200,
        population: int | None = None,
    ) -> WorldInstance: ...

    async def heartbeat(
        self,
        world_id: str,
        *,
        population: int | None = None,
        host: str | None = None,
        port: int | None = None,
    ) -> bool: ...

    async def deregister(self, world_id: str) -> bool: ...

    async def get(self, world_id: str) -> WorldInstance | None: ...

    async def list_instances(self) -> list[WorldInstance]: ...

    async def population(self, world_id: str) -> int: ...

    async def refresh_population(self, world_id: str) -> int: ...


@dataclass
class RedisWorldRegistry:
    """``server:{worldId}`` hash + ``servers`` index over :class:`RedisPort`.

    Shares the same Redis client / key family as :class:`PresenceService`
    (``users:{worldId}`` membership drives population refresh).
    """

    redis: RedisPort
    ttl_seconds: int = 60

    def _server_key(self, world_id: str) -> str:
        return f"{RedisKeyPrefix.SERVER.value}:{world_id}"

    def _servers_key(self) -> str:
        return RedisKeyPrefix.SERVERS.value

    def _users_key(self, world_id: str) -> str:
        return f"{RedisKeyPrefix.USERS.value}:{world_id}"

    async def _users_population(self, world_id: str) -> int:
        return await self.redis.scard(self._users_key(world_id))

    async def register(
        self,
        world_id: str,
        host: str,
        port: int,
        *,
        name: str = "",
        capacity: int = 200,
        population: int | None = None,
    ) -> WorldInstance:
        pop = await self._users_population(world_id) if population is None else population
        instance = WorldInstance(
            world_id=world_id,
            host=host,
            port=port,
            name=name,
            population=pop,
            capacity=capacity,
        )
        key = self._server_key(world_id)
        await self.redis.hset(
            key,
            mapping={
                _HASH_HOST: instance.host,
                _HASH_PORT: instance.port,
                _HASH_NAME: instance.name,
                _HASH_CAPACITY: instance.capacity,
                _HASH_POPULATION: instance.population,
            },
        )
        await self.redis.expire(key, self.ttl_seconds)
        await self.redis.sadd(self._servers_key(), world_id)
        return instance

    async def heartbeat(
        self,
        world_id: str,
        *,
        population: int | None = None,
        host: str | None = None,
        port: int | None = None,
    ) -> bool:
        current = await self.get(world_id)
        if current is None:
            return False
        mapping: dict[str, str | int] = {}
        if host is not None:
            mapping[_HASH_HOST] = host
        if port is not None:
            mapping[_HASH_PORT] = port
        if population is not None:
            mapping[_HASH_POPULATION] = population
        key = self._server_key(world_id)
        if mapping:
            await self.redis.hset(key, mapping=mapping)
        await self.redis.expire(key, self.ttl_seconds)
        await self.redis.sadd(self._servers_key(), world_id)
        return True

    async def deregister(self, world_id: str) -> bool:
        removed = await self.redis.delete(self._server_key(world_id))
        await self.redis.srem(self._servers_key(), world_id)
        return removed > 0

    async def get(self, world_id: str) -> WorldInstance | None:
        raw = await self.redis.hgetall(self._server_key(world_id))
        if not raw:
            return None
        fields = {
            (k.decode() if isinstance(k, bytes) else str(k)): (
                v.decode() if isinstance(v, bytes) else str(v)
            )
            for k, v in raw.items()
        }
        host = fields.get(_HASH_HOST, "")
        port_raw = fields.get(_HASH_PORT, "")
        if not host or not port_raw:
            return None
        try:
            port = int(port_raw)
            capacity = int(fields.get(_HASH_CAPACITY, "200"))
            population = int(fields.get(_HASH_POPULATION, "0"))
        except ValueError:
            return None
        return WorldInstance(
            world_id=world_id,
            host=host,
            port=port,
            name=fields.get(_HASH_NAME, ""),
            population=max(0, population),
            capacity=max(1, capacity),
        )

    async def list_instances(self) -> list[WorldInstance]:
        members = await self.redis.smembers(self._servers_key())
        world_ids = sorted(
            (m.decode() if isinstance(m, bytes) else str(m)) for m in members
        )
        instances: list[WorldInstance] = []
        stale: list[str] = []
        for world_id in world_ids:
            instance = await self.get(world_id)
            if instance is None:
                stale.append(world_id)
                continue
            instances.append(instance)
        if stale:
            await self.redis.srem(self._servers_key(), *stale)
        return instances

    async def population(self, world_id: str) -> int:
        instance = await self.get(world_id)
        if instance is not None:
            return instance.population
        return await self._users_population(world_id)

    async def refresh_population(self, world_id: str) -> int:
        """Stamp ``server:{id}.population`` from ``users:{id}``; no-op if unregistered."""
        pop = await self._users_population(world_id)
        await self.heartbeat(world_id, population=pop)
        return pop
