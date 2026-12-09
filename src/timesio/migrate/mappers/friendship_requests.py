"""Mapper: Timeline ``requests`` → Times.io ``friendships`` (``pending``)."""

from __future__ import annotations

from collections.abc import AsyncIterator, Mapping, Sequence
from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncSession

from timesio.enums import FriendshipStatus, MigrationEntity
from timesio.infra.models.friendship import Friendship
from timesio.infra.postgres import PostgresPort
from timesio.migrate.errors import MigrationError, MigrationFault
from timesio.migrate.source import MysqlSourcePort
from timesio.migrate.util import as_datetime, as_int

# Recipient is ``requests.penguin_id``; requester SWID → ``penguin_id`` edge owner.
_SOURCE_SELECT = """
SELECT
  p.id AS penguin_id,
  r.penguin_id AS friend_id,
  r.applied_on AS created_at
FROM requests r
INNER JOIN penguins p ON p.swid = r.requested_by
WHERE r.penguin_id IS NOT NULL
  AND r.penguin_id <> p.id
ORDER BY p.id, r.penguin_id
LIMIT :limit OFFSET :offset
""".strip()


class TargetPendingFriendship(BaseModel):
    """Pending buddy request edge ready for ``friendships`` upsert."""

    model_config = ConfigDict(extra="forbid")

    penguin_id: int = Field(ge=1)
    friend_id: int = Field(ge=1)
    status_code: str = Field(default=FriendshipStatus.PENDING.value)
    created_at: datetime | None = None

    @property
    def source_id(self) -> str:
        return f"{self.penguin_id}:{self.friend_id}"


class FriendshipRequestsMapper:
    """Pending requests: Timeline requests-by-SWID → Times.io pending friendships.

    Edge direction matches ``FriendsService.add_friend``: requester → recipient.
    """

    def __init__(
        self,
        source: MysqlSourcePort,
        target: PostgresPort | None = None,
    ) -> None:
        self._source = source
        self._target = target

    @property
    def key(self) -> str:
        return MigrationEntity.FRIENDSHIP_REQUESTS.value

    def map_row(self, source: dict[str, object]) -> TargetPendingFriendship:
        try:
            penguin_id = as_int(source["penguin_id"], field="penguin_id")
            friend_id = as_int(source["friend_id"], field="friend_id")
        except KeyError as exc:
            raise MigrationError(
                MigrationFault.SOURCE_ROW_INVALID,
                f"friendship request row missing required fields: {exc}",
            ) from exc
        if penguin_id == friend_id:
            raise MigrationError(
                MigrationFault.SOURCE_ROW_INVALID,
                "self-friendship request is not allowed",
            )
        return TargetPendingFriendship(
            penguin_id=penguin_id,
            friend_id=friend_id,
            status_code=FriendshipStatus.PENDING.value,
            created_at=as_datetime(source.get("created_at"), field="created_at"),
        )

    async def fetch_batches(
        self,
        *,
        batch_size: int,
    ) -> AsyncIterator[Sequence[dict[str, object]]]:
        offset = 0
        while True:
            rows = await self._source.fetch_dicts(
                _SOURCE_SELECT,
                params={"limit": batch_size, "offset": offset},
            )
            if not rows:
                break
            yield rows
            if len(rows) < batch_size:
                break
            offset += batch_size

    async def apply_batch(self, rows: Sequence[TargetPendingFriendship]) -> int:
        if self._target is None:
            raise MigrationError(
                MigrationFault.APPLY_WITHOUT_TARGET,
                "FriendshipRequestsMapper requires a Postgres target for apply mode",
            )
        if not rows:
            return 0

        async with self._target.session() as session:
            assert isinstance(session, AsyncSession)
            written = await self._upsert(session, rows)
            await session.commit()
            return written

    async def _upsert(
        self,
        session: AsyncSession,
        rows: Sequence[TargetPendingFriendship],
    ) -> int:
        by_pair: dict[tuple[int, int], TargetPendingFriendship] = {}
        for row in rows:
            by_pair[(row.penguin_id, row.friend_id)] = row
        values: list[dict[str, Any]] = []
        for row in by_pair.values():
            payload: dict[str, Any] = {
                "penguin_id": row.penguin_id,
                "friend_id": row.friend_id,
                "status_code": row.status_code,
            }
            if row.created_at is not None:
                payload["created_at"] = row.created_at
            values.append(payload)
        stmt = pg_insert(Friendship).values(values)
        # Never overwrite an existing edge (accepted/blocked stay authoritative).
        stmt = stmt.on_conflict_do_nothing(constraint="uq_friendships_pair")
        await session.execute(stmt)
        return len(values)

    def preview(self, mapped: TargetPendingFriendship) -> Mapping[str, object]:
        return {
            "penguin_id": mapped.penguin_id,
            "friend_id": mapped.friend_id,
            "status_code": mapped.status_code,
            "has_created_at": mapped.created_at is not None,
        }
