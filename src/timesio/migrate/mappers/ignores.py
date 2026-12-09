"""Mapper: Timeline ``ignores`` → Times.io ``ignore_list``."""

from __future__ import annotations

from collections.abc import AsyncIterator, Mapping, Sequence
from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncSession

from timesio.enums import MigrationEntity
from timesio.infra.models.ignore import IgnoreListEntry
from timesio.infra.postgres import PostgresPort
from timesio.migrate.errors import MigrationError, MigrationFault
from timesio.migrate.source import MysqlSourcePort
from timesio.migrate.util import as_datetime, as_int

_SOURCE_SELECT = """
SELECT
  penguin_id,
  ignored AS ignore_id,
  ignored_on AS created_at
FROM ignores
WHERE penguin_id IS NOT NULL
  AND ignored IS NOT NULL
  AND penguin_id <> ignored
ORDER BY penguin_id, ignored
LIMIT :limit OFFSET :offset
""".strip()


class TargetIgnore(BaseModel):
    """Directed ignore edge ready for ``ignore_list`` upsert."""

    model_config = ConfigDict(extra="forbid")

    penguin_id: int = Field(ge=1)
    ignore_id: int = Field(ge=1)
    created_at: datetime | None = None

    @property
    def source_id(self) -> str:
        return f"{self.penguin_id}:{self.ignore_id}"


class IgnoresMapper:
    """Block list: Timeline ignores → Times.io ignore_list."""

    def __init__(
        self,
        source: MysqlSourcePort,
        target: PostgresPort | None = None,
    ) -> None:
        self._source = source
        self._target = target

    @property
    def key(self) -> str:
        return MigrationEntity.IGNORES.value

    def map_row(self, source: dict[str, object]) -> TargetIgnore:
        try:
            penguin_id = as_int(source["penguin_id"], field="penguin_id")
            ignore_raw = source.get("ignore_id", source.get("ignored"))
            ignore_id = as_int(ignore_raw, field="ignore_id")
        except KeyError as exc:
            raise MigrationError(
                MigrationFault.SOURCE_ROW_INVALID,
                f"ignore row missing required fields: {exc}",
            ) from exc
        if penguin_id == ignore_id:
            raise MigrationError(
                MigrationFault.SOURCE_ROW_INVALID,
                "self-ignore is not allowed",
            )
        return TargetIgnore(
            penguin_id=penguin_id,
            ignore_id=ignore_id,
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

    async def apply_batch(self, rows: Sequence[TargetIgnore]) -> int:
        if self._target is None:
            raise MigrationError(
                MigrationFault.APPLY_WITHOUT_TARGET,
                "IgnoresMapper requires a Postgres target for apply mode",
            )
        if not rows:
            return 0

        async with self._target.session() as session:
            assert isinstance(session, AsyncSession)
            written = await self._upsert(session, rows)
            await session.commit()
            return written

    async def _upsert(self, session: AsyncSession, rows: Sequence[TargetIgnore]) -> int:
        by_pair: dict[tuple[int, int], TargetIgnore] = {}
        for row in rows:
            by_pair[(row.penguin_id, row.ignore_id)] = row
        values: list[dict[str, Any]] = []
        for row in by_pair.values():
            payload: dict[str, Any] = {
                "penguin_id": row.penguin_id,
                "ignore_id": row.ignore_id,
            }
            if row.created_at is not None:
                payload["created_at"] = row.created_at
            values.append(payload)
        stmt = pg_insert(IgnoreListEntry).values(values)
        stmt = stmt.on_conflict_do_nothing(
            index_elements=[IgnoreListEntry.penguin_id, IgnoreListEntry.ignore_id]
        )
        await session.execute(stmt)
        return len(values)

    def preview(self, mapped: TargetIgnore) -> Mapping[str, object]:
        return {
            "penguin_id": mapped.penguin_id,
            "ignore_id": mapped.ignore_id,
            "has_created_at": mapped.created_at is not None,
        }
