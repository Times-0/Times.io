"""Mapper: Timeline ``bans`` → Times.io ``bans`` (typed ``BanReasonCode``)."""

from __future__ import annotations

from collections.abc import AsyncIterator, Mapping, Sequence
from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncSession

from timesio.enums import BanReasonCode, MigrationEntity
from timesio.infra.models.ban import Ban
from timesio.infra.postgres import PostgresPort
from timesio.migrate.errors import MigrationError, MigrationFault
from timesio.migrate.source import MysqlSourcePort
from timesio.migrate.util import as_datetime, as_int, as_optional_int

_SOURCE_SELECT = """
SELECT
  id,
  penguin_id,
  moderator AS issued_by_id,
  comment AS notes,
  time AS starts_at,
  expire AS ends_at,
  type AS timeline_type
FROM bans
WHERE penguin_id IS NOT NULL
ORDER BY id
LIMIT :limit OFFSET :offset
""".strip()


class TargetBan(BaseModel):
    """One ban event ready for Times.io ``bans`` upsert."""

    model_config = ConfigDict(extra="forbid")

    id: int = Field(ge=1)
    penguin_id: int = Field(ge=1)
    reason_code: str = Field(default=BanReasonCode.MANUAL.value)
    issued_by_id: int | None = None
    starts_at: datetime
    ends_at: datetime | None = None
    notes: str | None = None
    timeline_type: int | None = None

    @property
    def source_id(self) -> int:
        return self.id


def _compose_notes(*, comment: object, timeline_type: int | None) -> str | None:
    parts: list[str] = []
    if comment is None:
        pass
    elif isinstance(comment, str):
        cleaned = comment.strip()
        if cleaned:
            parts.append(cleaned)
    else:
        raise MigrationError(
            MigrationFault.SOURCE_ROW_INVALID,
            "bans.comment must be str|None",
        )
    if timeline_type is not None:
        parts.append(f"timeline_type={timeline_type}")
    return " | ".join(parts) if parts else None


class BansMapper:
    """Moderation history: Timeline bans → Times.io bans with typed reason codes."""

    def __init__(
        self,
        source: MysqlSourcePort,
        target: PostgresPort | None = None,
    ) -> None:
        self._source = source
        self._target = target

    @property
    def key(self) -> str:
        return MigrationEntity.BANS.value

    def map_row(self, source: dict[str, object]) -> TargetBan:
        try:
            row_id = as_int(source["id"], field="id")
            penguin_id = as_int(source["penguin_id"], field="penguin_id")
        except KeyError as exc:
            raise MigrationError(
                MigrationFault.SOURCE_ROW_INVALID,
                f"ban row missing required fields: {exc}",
            ) from exc

        starts_at = as_datetime(source.get("starts_at"), field="starts_at")
        if starts_at is None:
            raise MigrationError(
                MigrationFault.SOURCE_ROW_INVALID,
                "bans.starts_at (time) is required",
            )
        ends_at = as_datetime(source.get("ends_at"), field="ends_at")
        issued_raw = source.get("issued_by_id", source.get("moderator"))
        issued_by_id = as_optional_int(issued_raw, field="issued_by_id", zero_as_none=True)
        type_raw = source.get("timeline_type", source.get("type"))
        timeline_type = (
            None if type_raw is None else as_int(type_raw, field="timeline_type")
        )
        notes = _compose_notes(
            comment=source.get("notes", source.get("comment")),
            timeline_type=timeline_type,
        )
        return TargetBan(
            id=row_id,
            penguin_id=penguin_id,
            reason_code=BanReasonCode.MANUAL.value,
            issued_by_id=issued_by_id,
            starts_at=starts_at,
            ends_at=ends_at,
            notes=notes,
            timeline_type=timeline_type,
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

    async def apply_batch(self, rows: Sequence[TargetBan]) -> int:
        if self._target is None:
            raise MigrationError(
                MigrationFault.APPLY_WITHOUT_TARGET,
                "BansMapper requires a Postgres target for apply mode",
            )
        if not rows:
            return 0

        async with self._target.session() as session:
            assert isinstance(session, AsyncSession)
            written = await self._upsert(session, rows)
            await session.commit()
            return written

    async def _upsert(self, session: AsyncSession, rows: Sequence[TargetBan]) -> int:
        by_id: dict[int, TargetBan] = {row.id: row for row in rows}
        values: list[dict[str, Any]] = []
        for row in by_id.values():
            values.append(
                {
                    "id": row.id,
                    "penguin_id": row.penguin_id,
                    "reason_code": row.reason_code,
                    "issued_by_id": row.issued_by_id,
                    "starts_at": row.starts_at,
                    "ends_at": row.ends_at,
                    "notes": row.notes,
                }
            )
        stmt = pg_insert(Ban).values(values)
        stmt = stmt.on_conflict_do_update(
            index_elements=[Ban.id],
            set_={
                "penguin_id": stmt.excluded.penguin_id,
                "reason_code": stmt.excluded.reason_code,
                "issued_by_id": stmt.excluded.issued_by_id,
                "starts_at": stmt.excluded.starts_at,
                "ends_at": stmt.excluded.ends_at,
                "notes": stmt.excluded.notes,
            },
        )
        await session.execute(stmt)
        return len(values)

    def preview(self, mapped: TargetBan) -> Mapping[str, object]:
        return {
            "id": mapped.id,
            "penguin_id": mapped.penguin_id,
            "reason_code": mapped.reason_code,
            "issued_by_id": mapped.issued_by_id,
            "has_ends_at": mapped.ends_at is not None,
            "timeline_type": mapped.timeline_type,
            "has_notes": mapped.notes is not None,
        }
