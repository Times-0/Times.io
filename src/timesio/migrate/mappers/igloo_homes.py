"""Mapper: Timeline active ``igloos`` → Times.io ``igloo_homes``."""

from __future__ import annotations

from collections.abc import AsyncIterator, Mapping, Sequence
from typing import Any

from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncSession

from timesio.enums import IglooPrivacy, MigrationEntity
from timesio.infra.models.igloo import IglooHome
from timesio.infra.postgres import PostgresPort
from timesio.migrate.errors import MigrationError, MigrationFault
from timesio.migrate.source import MysqlSourcePort
from timesio.migrate.util import as_bool, as_int, as_optional_int

# Active home only: penguins.igloo pointer (Times.io is 1:1 per penguin).
_SOURCE_SELECT = """
SELECT
  i.id AS source_igloo_id,
  i.penguin_id,
  i.type AS igloo_type_id,
  i.floor AS floor_id,
  i.music AS music_id,
  i.location AS location_id,
  i.locked
FROM igloos i
INNER JOIN penguins p ON p.id = i.penguin_id AND p.igloo = i.id
ORDER BY i.penguin_id
LIMIT :limit OFFSET :offset
""".strip()


class TargetIglooHome(BaseModel):
    """Active igloo home config ready for ``igloo_homes`` upsert."""

    model_config = ConfigDict(extra="forbid")

    penguin_id: int = Field(ge=1)
    source_igloo_id: int = Field(ge=1)
    igloo_type_id: int = Field(ge=1)
    floor_id: int | None = None
    music_id: int | None = None
    location_id: int | None = None
    privacy_code: str = Field(default=IglooPrivacy.OPEN.value)

    @property
    def source_id(self) -> int:
        return self.source_igloo_id


def _privacy_from_locked(locked: object) -> str:
    # Timeline locked=1 ≈ closed (friends); locked=0 ≈ open.
    if as_bool(locked, field="locked"):
        return IglooPrivacy.FRIENDS.value
    return IglooPrivacy.OPEN.value


class IglooHomesMapper:
    """Active home shell: Timeline igloos (via penguins.igloo) → igloo_homes."""

    def __init__(
        self,
        source: MysqlSourcePort,
        target: PostgresPort | None = None,
    ) -> None:
        self._source = source
        self._target = target

    @property
    def key(self) -> str:
        return MigrationEntity.IGLOO_HOMES.value

    def map_row(self, source: dict[str, object]) -> TargetIglooHome:
        try:
            penguin_id = as_int(source["penguin_id"], field="penguin_id")
            source_igloo_id = as_int(source["source_igloo_id"], field="source_igloo_id")
            igloo_type_id = as_int(source["igloo_type_id"], field="igloo_type_id")
            locked = source.get("locked", 1)
        except KeyError as exc:
            raise MigrationError(
                MigrationFault.SOURCE_ROW_INVALID,
                f"igloo home row missing required fields: {exc}",
            ) from exc
        if igloo_type_id < 1:
            raise MigrationError(
                MigrationFault.SOURCE_ROW_INVALID,
                "igloo_type_id must be >= 1",
            )
        return TargetIglooHome(
            penguin_id=penguin_id,
            source_igloo_id=source_igloo_id,
            igloo_type_id=igloo_type_id,
            floor_id=as_optional_int(source.get("floor_id"), field="floor_id", zero_as_none=True),
            music_id=as_optional_int(source.get("music_id"), field="music_id", zero_as_none=True),
            location_id=as_optional_int(
                source.get("location_id"),
                field="location_id",
                zero_as_none=True,
            ),
            privacy_code=_privacy_from_locked(locked),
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

    async def apply_batch(self, rows: Sequence[TargetIglooHome]) -> int:
        if self._target is None:
            raise MigrationError(
                MigrationFault.APPLY_WITHOUT_TARGET,
                "IglooHomesMapper requires a Postgres target for apply mode",
            )
        if not rows:
            return 0

        async with self._target.session() as session:
            assert isinstance(session, AsyncSession)
            written = await self._upsert(session, rows)
            await session.commit()
            return written

    async def _upsert(self, session: AsyncSession, rows: Sequence[TargetIglooHome]) -> int:
        by_penguin: dict[int, TargetIglooHome] = {}
        for row in rows:
            by_penguin[row.penguin_id] = row
        values: list[dict[str, Any]] = [
            {
                "penguin_id": row.penguin_id,
                "igloo_type_id": row.igloo_type_id,
                "floor_id": row.floor_id,
                "music_id": row.music_id,
                "location_id": row.location_id,
                "privacy_code": row.privacy_code,
            }
            for row in by_penguin.values()
        ]
        stmt = pg_insert(IglooHome).values(values)
        stmt = stmt.on_conflict_do_update(
            index_elements=[IglooHome.penguin_id],
            set_={
                "igloo_type_id": stmt.excluded.igloo_type_id,
                "floor_id": stmt.excluded.floor_id,
                "music_id": stmt.excluded.music_id,
                "location_id": stmt.excluded.location_id,
                "privacy_code": stmt.excluded.privacy_code,
            },
        )
        await session.execute(stmt)
        return len(values)

    def preview(self, mapped: TargetIglooHome) -> Mapping[str, object]:
        return {
            "penguin_id": mapped.penguin_id,
            "source_igloo_id": mapped.source_igloo_id,
            "igloo_type_id": mapped.igloo_type_id,
            "floor_id": mapped.floor_id,
            "music_id": mapped.music_id,
            "location_id": mapped.location_id,
            "privacy_code": mapped.privacy_code,
        }
