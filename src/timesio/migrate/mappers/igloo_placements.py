"""Mapper: Timeline ``igloo_furnitures`` (active home) → ``igloo_placements``."""

from __future__ import annotations

from collections.abc import AsyncIterator, Mapping, Sequence
from typing import Any

from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import delete
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncSession

from timesio.enums import MigrationEntity
from timesio.infra.models.igloo import IglooPlacement
from timesio.infra.postgres import PostgresPort
from timesio.migrate.errors import MigrationError, MigrationFault
from timesio.migrate.source import MysqlSourcePort
from timesio.migrate.util import as_int

# Only furniture inside the active igloo pointed at by penguins.igloo.
_SOURCE_SELECT = """
SELECT
  f.id AS source_placement_id,
  i.penguin_id,
  f.furn_id AS furniture_type_id,
  f.x,
  f.y,
  f.rotate AS rotation,
  f.frame
FROM igloo_furnitures f
INNER JOIN igloos i ON i.id = f.igloo_id
INNER JOIN penguins p ON p.id = i.penguin_id AND p.igloo = i.id
ORDER BY f.id
LIMIT :limit OFFSET :offset
""".strip()


class TargetIglooPlacement(BaseModel):
    """One furniture placement ready for ``igloo_placements`` insert."""

    model_config = ConfigDict(extra="forbid")

    source_placement_id: int = Field(ge=1)
    penguin_id: int = Field(ge=1)
    furniture_type_id: int = Field(ge=1)
    x: int = 0
    y: int = 0
    rotation: int = 0
    frame: int = 0

    @property
    def source_id(self) -> int:
        return self.source_placement_id


class IglooPlacementsMapper:
    """Layout rows for the active home (run after ``igloo_homes``)."""

    def __init__(
        self,
        source: MysqlSourcePort,
        target: PostgresPort | None = None,
    ) -> None:
        self._source = source
        self._target = target
        self._cleared_penguins: set[int] = set()

    @property
    def key(self) -> str:
        return MigrationEntity.IGLOO_PLACEMENTS.value

    def map_row(self, source: dict[str, object]) -> TargetIglooPlacement:
        try:
            return TargetIglooPlacement(
                source_placement_id=as_int(
                    source["source_placement_id"],
                    field="source_placement_id",
                ),
                penguin_id=as_int(source["penguin_id"], field="penguin_id"),
                furniture_type_id=as_int(source["furniture_type_id"], field="furniture_type_id"),
                x=as_int(source.get("x", 0), field="x"),
                y=as_int(source.get("y", 0), field="y"),
                rotation=as_int(source.get("rotation", source.get("rotate", 0)), field="rotation"),
                frame=as_int(source.get("frame", 0), field="frame"),
            )
        except KeyError as exc:
            raise MigrationError(
                MigrationFault.SOURCE_ROW_INVALID,
                f"igloo placement row missing required fields: {exc}",
            ) from exc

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

    async def apply_batch(self, rows: Sequence[TargetIglooPlacement]) -> int:
        if self._target is None:
            raise MigrationError(
                MigrationFault.APPLY_WITHOUT_TARGET,
                "IglooPlacementsMapper requires a Postgres target for apply mode",
            )
        if not rows:
            return 0

        async with self._target.session() as session:
            assert isinstance(session, AsyncSession)
            written = await self._replace_for_penguins(session, rows)
            await session.commit()
            return written

    async def _replace_for_penguins(
        self,
        session: AsyncSession,
        rows: Sequence[TargetIglooPlacement],
    ) -> int:
        """Idempotent replace: clear each penguin's placements once, then insert."""
        values: list[dict[str, Any]] = []
        for row in rows:
            if row.penguin_id not in self._cleared_penguins:
                await session.execute(
                    delete(IglooPlacement).where(IglooPlacement.penguin_id == row.penguin_id)
                )
                self._cleared_penguins.add(row.penguin_id)
            values.append(
                {
                    "penguin_id": row.penguin_id,
                    "furniture_type_id": row.furniture_type_id,
                    "x": row.x,
                    "y": row.y,
                    "rotation": row.rotation,
                    "frame": row.frame,
                }
            )
        if not values:
            return 0
        await session.execute(pg_insert(IglooPlacement).values(values))
        return len(values)

    def preview(self, mapped: TargetIglooPlacement) -> Mapping[str, object]:
        return {
            "source_placement_id": mapped.source_placement_id,
            "penguin_id": mapped.penguin_id,
            "furniture_type_id": mapped.furniture_type_id,
            "x": mapped.x,
            "y": mapped.y,
            "rotation": mapped.rotation,
            "frame": mapped.frame,
        }
