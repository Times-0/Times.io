"""Mapper: Timeline ``assets`` → owned furniture / floors / igloos / locations."""

from __future__ import annotations

from collections.abc import AsyncIterator, Mapping, Sequence
from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncSession

from timesio.enums import MigrationEntity, TimelineAssetKind
from timesio.infra.models.floor import OwnedFloor
from timesio.infra.models.furniture import OwnedFurniture
from timesio.infra.models.igloo import OwnedIglooType
from timesio.infra.models.location import OwnedLocation
from timesio.infra.postgres import PostgresPort
from timesio.migrate.errors import MigrationError, MigrationFault
from timesio.migrate.source import MysqlSourcePort
from timesio.migrate.util import as_datetime, as_int

_SOURCE_SELECT = """
SELECT
  penguin_id,
  item,
  type,
  quantity,
  purchased AS acquired_at
FROM assets
ORDER BY penguin_id, type, item
LIMIT :limit OFFSET :offset
""".strip()


class TargetOwnedAsset(BaseModel):
    """One Timeline asset row mapped onto a Times.io ownership table."""

    model_config = ConfigDict(extra="forbid")

    penguin_id: int = Field(ge=1)
    kind: TimelineAssetKind
    catalog_id: int = Field(ge=1)
    quantity: int = Field(default=1, ge=1)
    acquired_at: datetime | None = None

    @property
    def source_id(self) -> str:
        return f"{self.penguin_id}:{self.kind.value}:{self.catalog_id}"


def _parse_kind(raw: object) -> TimelineAssetKind:
    if not isinstance(raw, str):
        raise MigrationError(
            MigrationFault.SOURCE_ROW_INVALID,
            f"assets.type must be str, got {type(raw)!r}",
        )
    cleaned = raw.strip().lower()
    try:
        return TimelineAssetKind(cleaned)
    except ValueError as exc:
        raise MigrationError(
            MigrationFault.SOURCE_ROW_INVALID,
            f"unknown assets.type {raw!r}",
        ) from exc


class AssetsMapper:
    """Igloo asset ownership: Timeline assets → Times.io owned_* tables."""

    def __init__(
        self,
        source: MysqlSourcePort,
        target: PostgresPort | None = None,
    ) -> None:
        self._source = source
        self._target = target

    @property
    def key(self) -> str:
        return MigrationEntity.ASSETS.value

    def map_row(self, source: dict[str, object]) -> TargetOwnedAsset:
        try:
            penguin_id = as_int(source["penguin_id"], field="penguin_id")
            catalog_id = as_int(source["item"], field="item")
            kind = _parse_kind(source["type"])
        except KeyError as exc:
            raise MigrationError(
                MigrationFault.SOURCE_ROW_INVALID,
                f"assets row missing required fields: {exc}",
            ) from exc

        quantity_raw = source.get("quantity", 1)
        quantity = as_int(quantity_raw if quantity_raw is not None else 1, field="quantity")
        if quantity < 1:
            raise MigrationError(MigrationFault.SOURCE_ROW_INVALID, "quantity must be >= 1")
        if kind is not TimelineAssetKind.FURNITURE and quantity != 1:
            # Non-furniture ownership is a set; coerce surplus to 1.
            quantity = 1

        return TargetOwnedAsset(
            penguin_id=penguin_id,
            kind=kind,
            catalog_id=catalog_id,
            quantity=quantity,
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

    async def apply_batch(self, rows: Sequence[TargetOwnedAsset]) -> int:
        if self._target is None:
            raise MigrationError(
                MigrationFault.APPLY_WITHOUT_TARGET,
                "AssetsMapper requires a Postgres target for apply mode",
            )
        if not rows:
            return 0

        async with self._target.session() as session:
            assert isinstance(session, AsyncSession)
            written = await self._upsert(session, rows)
            await session.commit()
            return written

    async def _upsert(self, session: AsyncSession, rows: Sequence[TargetOwnedAsset]) -> int:
        furniture = self._coalesce_furniture(rows)
        igloos = self._coalesce_set(rows, TimelineAssetKind.IGLOO)
        floors = self._coalesce_set(rows, TimelineAssetKind.FLOOR)
        locations = self._coalesce_set(rows, TimelineAssetKind.LOCATION)
        written = 0

        if furniture:
            values = [
                {
                    "penguin_id": row.penguin_id,
                    "furniture_type_id": row.catalog_id,
                    "quantity": row.quantity,
                    **(
                        {"acquired_at": row.acquired_at}
                        if row.acquired_at is not None
                        else {}
                    ),
                }
                for row in furniture
            ]
            stmt = pg_insert(OwnedFurniture).values(values)
            stmt = stmt.on_conflict_do_update(
                index_elements=[OwnedFurniture.penguin_id, OwnedFurniture.furniture_type_id],
                set_={"quantity": stmt.excluded.quantity},
            )
            await session.execute(stmt)
            written += len(values)

        written += await self._upsert_set(
            session,
            igloos,
            model=OwnedIglooType,
            id_column="igloo_type_id",
            conflict=(OwnedIglooType.penguin_id, OwnedIglooType.igloo_type_id),
        )
        written += await self._upsert_set(
            session,
            floors,
            model=OwnedFloor,
            id_column="floor_id",
            conflict=(OwnedFloor.penguin_id, OwnedFloor.floor_id),
        )
        written += await self._upsert_set(
            session,
            locations,
            model=OwnedLocation,
            id_column="location_id",
            conflict=(OwnedLocation.penguin_id, OwnedLocation.location_id),
        )
        return written

    async def _upsert_set(
        self,
        session: AsyncSession,
        rows: Sequence[TargetOwnedAsset],
        *,
        model: type[Any],
        id_column: str,
        conflict: tuple[Any, Any],
    ) -> int:
        if not rows:
            return 0
        values: list[dict[str, Any]] = []
        for row in rows:
            payload: dict[str, Any] = {
                "penguin_id": row.penguin_id,
                id_column: row.catalog_id,
            }
            if row.acquired_at is not None:
                payload["acquired_at"] = row.acquired_at
            values.append(payload)
        stmt = pg_insert(model).values(values)
        stmt = stmt.on_conflict_do_nothing(index_elements=list(conflict))
        await session.execute(stmt)
        return len(values)

    def _coalesce_furniture(self, rows: Sequence[TargetOwnedAsset]) -> list[TargetOwnedAsset]:
        merged: dict[tuple[int, int], TargetOwnedAsset] = {}
        for row in rows:
            if row.kind is not TimelineAssetKind.FURNITURE:
                continue
            key = (row.penguin_id, row.catalog_id)
            existing = merged.get(key)
            if existing is None:
                merged[key] = row
            else:
                merged[key] = existing.model_copy(
                    update={"quantity": existing.quantity + row.quantity}
                )
        return list(merged.values())

    def _coalesce_set(
        self,
        rows: Sequence[TargetOwnedAsset],
        kind: TimelineAssetKind,
    ) -> list[TargetOwnedAsset]:
        merged: dict[tuple[int, int], TargetOwnedAsset] = {}
        for row in rows:
            if row.kind is not kind:
                continue
            key = (row.penguin_id, row.catalog_id)
            merged.setdefault(key, row)
        return list(merged.values())

    def preview(self, mapped: TargetOwnedAsset) -> Mapping[str, object]:
        return {
            "penguin_id": mapped.penguin_id,
            "kind": mapped.kind.value,
            "catalog_id": mapped.catalog_id,
            "quantity": mapped.quantity,
            "has_acquired_at": mapped.acquired_at is not None,
        }
