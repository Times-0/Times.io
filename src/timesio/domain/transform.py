"""Player avatar transformation (AS2/AS3 ``pt#spts``).

Clean-room: MIT Houdini ``XTPacket('pt', 'spts')`` contract (not Timeline GPL).
Sets the hot ``PlayerRuntime.avatar`` sprite id and optionally persists it on
``penguin_profiles.avatar``. Room peers learn via single-form ``spts``.
"""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from typing import Protocol

from sqlalchemy import update

from timesio.domain.player import PlayerRuntime
from timesio.errors import DomainError, WireError
from timesio.infra.models.profile import PenguinProfile
from timesio.infra.postgres import PostgresPort

TRANSFORM_COOLDOWN_SECONDS = 1.0


class TransformError(DomainError):
    """Avatar-transform domain failure with an optional wire mapping."""

    def __init__(self, message: str, *, wire: WireError | None = None) -> None:
        self.wire = wire
        super().__init__(message)


class TransformStore(Protocol):
    """Persistence port for ``penguin_profiles.avatar`` (Postgres SoR)."""

    async def get_avatar(self, penguin_id: int) -> int: ...

    async def set_avatar(self, penguin_id: int, avatar_id: int) -> None: ...


@dataclass
class MemoryTransformStore:
    """Process-local avatar ids for unit tests / local worlds."""

    avatars: dict[int, int] = field(default_factory=dict)

    async def get_avatar(self, penguin_id: int) -> int:
        return self.avatars.get(penguin_id, 0)

    async def set_avatar(self, penguin_id: int, avatar_id: int) -> None:
        self.avatars[penguin_id] = avatar_id


@dataclass
class PostgresTransformStore:
    """Postgres-backed avatar column on ``penguin_profiles``."""

    postgres: PostgresPort

    async def get_avatar(self, penguin_id: int) -> int:
        async with self.postgres.session() as session:
            row = await session.get(PenguinProfile, penguin_id)
        if row is None:
            return 0
        return int(row.avatar)

    async def set_avatar(self, penguin_id: int, avatar_id: int) -> None:
        async with self.postgres.session() as session, session.begin():
            result = await session.execute(
                update(PenguinProfile)
                .where(PenguinProfile.penguin_id == penguin_id)
                .values(avatar=avatar_id)
            )
            if int(getattr(result, "rowcount", 0) or 0) < 1:
                raise TransformError(
                    f"profile missing for penguin {penguin_id}",
                    wire=WireError.ITEM_NOT_FOUND,
                )


@dataclass(frozen=True, slots=True)
class TransformResult:
    """Successful avatar change ready for room broadcast."""

    penguin_id: int
    avatar_id: int


@dataclass
class TransformService:
    """Typed façade: cooldown + hot avatar + durable profile write."""

    store: TransformStore = field(default_factory=MemoryTransformStore)
    cooldown_seconds: float = TRANSFORM_COOLDOWN_SECONDS
    _last_transform: dict[int, float] = field(default_factory=dict, init=False, repr=False)

    async def set_transform(
        self,
        player: PlayerRuntime,
        avatar_id: int,
        *,
        persist: bool = True,
    ) -> TransformResult | TransformError:
        """Apply ``avatar_id`` (``0`` clears to default penguin sprite)."""
        if avatar_id < 0:
            return TransformError(
                f"invalid avatar {avatar_id}",
                wire=WireError.ITEM_NOT_FOUND,
            )

        now = time.monotonic()
        last = self._last_transform.get(player.penguin_id)
        if last is not None and (now - last) < self.cooldown_seconds:
            return TransformError("transform cooldown", wire=WireError.BUSY)
        self._last_transform[player.penguin_id] = now

        if persist:
            await self.store.set_avatar(player.penguin_id, avatar_id)
        player.avatar = avatar_id
        return TransformResult(penguin_id=player.penguin_id, avatar_id=avatar_id)


__all__ = [
    "TRANSFORM_COOLDOWN_SECONDS",
    "MemoryTransformStore",
    "PostgresTransformStore",
    "TransformError",
    "TransformResult",
    "TransformService",
    "TransformStore",
]
