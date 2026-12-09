"""Mapper: Timeline ``inventories`` → Times.io ``inventory``."""

from __future__ import annotations

from collections.abc import AsyncIterator, Mapping, Sequence
from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncSession

from timesio.enums import MigrationEntity
from timesio.infra.models.inventory import InventoryEntry
from timesio.infra.postgres import PostgresPort
from timesio.migrate.errors import MigrationError, MigrationFault
from timesio.migrate.source import MysqlSourcePort
from timesio.migrate.util import as_datetime, as_int

_SOURCE_SELECT = """
SELECT
  penguin_id,
  item AS item_id,
  purchased AS acquired_at
FROM inventories
ORDER BY penguin_id, item
LIMIT :limit OFFSET :offset
""".strip()


class TargetInventoryEntry(BaseModel):
    """One owned clothing/award item ready for ``inventory`` upsert."""

    model_config = ConfigDict(extra="forbid")

    penguin_id: int = Field(ge=1)
    item_id: int = Field(ge=1)
    acquired_at: datetime | None = None

    @property
    def source_id(self) -> str:
        return f"{self.penguin_id}:{self.item_id}"


class InventoryMapper:
    """Clothing inventory set: Timeline inventories → Times.io inventory."""

    def __init__(
        self,
        source: MysqlSourcePort,
        target: PostgresPort | None = None,
    ) -> None:
        self._source = source
        self._target = target

    @property
    def key(self) -> str:
        return MigrationEntity.INVENTORY.value

    def map_row(self, source: dict[str, object]) -> TargetInventoryEntry:
        try:
            penguin_id = as_int(source["penguin_id"], field="penguin_id")
            item_raw = source.get("item_id", source.get("item"))
            item_id = as_int(item_raw, field="item_id")
        except KeyError as exc:
            raise MigrationError(
                MigrationFault.SOURCE_ROW_INVALID,
                f"inventory row missing required fields: {exc}",
            ) from exc
        if penguin_id < 1 or item_id < 1:
            raise MigrationError(
                MigrationFault.SOURCE_ROW_INVALID,
                "penguin_id and item_id must be >= 1",
            )
        return TargetInventoryEntry(
            penguin_id=penguin_id,
            item_id=item_id,
            acquired_at=as_datetime(source.get("acquired_at"), field="acquired_at"),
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

    async def apply_batch(self, rows: Sequence[TargetInventoryEntry]) -> int:
        if self._target is None:
            raise MigrationError(
                MigrationFault.APPLY_WITHOUT_TARGET,
                "InventoryMapper requires a Postgres target for apply mode",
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
        rows: Sequence[TargetInventoryEntry],
    ) -> int:
        values: list[dict[str, Any]] = []
        seen: set[tuple[int, int]] = set()
        for row in rows:
            key = (row.penguin_id, row.item_id)
            if key in seen:
                continue
            seen.add(key)
            payload: dict[str, Any] = {
                "penguin_id": row.penguin_id,
                "item_id": row.item_id,
            }
            if row.acquired_at is not None:
                payload["acquired_at"] = row.acquired_at
            values.append(payload)

        stmt = pg_insert(InventoryEntry).values(values)
        stmt = stmt.on_conflict_do_update(
            index_elements=[InventoryEntry.penguin_id, InventoryEntry.item_id],
            set_={
                "acquired_at": stmt.excluded.acquired_at,
            },
        )
        await session.execute(stmt)
        return len(values)

    def preview(self, mapped: TargetInventoryEntry) -> Mapping[str, object]:
        return {
            "penguin_id": mapped.penguin_id,
            "item_id": mapped.item_id,
            "has_acquired_at": mapped.acquired_at is not None,
        }
