"""Orchestrate registered entity mappers under dry-run or apply mode."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any

from pydantic import BaseModel

from timesio.enums import MigrationEntity
from timesio.infra.postgres import AsyncPostgres, PostgresPort
from timesio.migrate.config import MigrationSettings
from timesio.migrate.errors import MigrationError, MigrationFault
from timesio.migrate.framework import EntityReport, MappedRow, MigrationReport
from timesio.migrate.mappers.assets import AssetsMapper
from timesio.migrate.mappers.avatars import AvatarsMapper
from timesio.migrate.mappers.bans import BansMapper
from timesio.migrate.mappers.coins import CoinsMapper
from timesio.migrate.mappers.friendship_requests import FriendshipRequestsMapper
from timesio.migrate.mappers.friendships import FriendshipsMapper
from timesio.migrate.mappers.igloo_homes import IglooHomesMapper
from timesio.migrate.mappers.igloo_placements import IglooPlacementsMapper
from timesio.migrate.mappers.ignores import IgnoresMapper
from timesio.migrate.mappers.inventory import InventoryMapper
from timesio.migrate.mappers.penguins import PenguinMapper
from timesio.migrate.source import AsyncMysqlSource, MysqlSourcePort


def _source_id(mapped: BaseModel) -> int | str:
    if hasattr(mapped, "source_id"):
        value = mapped.source_id
        if isinstance(value, (int, str)):
            return value
    raw_id = getattr(mapped, "id", None)
    if isinstance(raw_id, (int, str)):
        return raw_id
    return repr(mapped)


class MigrationRunner:
    """Libraries-first runner: map → (optional) write; default dry-run."""

    def __init__(
        self,
        settings: MigrationSettings,
        *,
        source: MysqlSourcePort | None = None,
        target: PostgresPort | None = None,
        sample_limit: int = 3,
    ) -> None:
        self.settings = settings
        self._owns_source = source is None
        self._owns_target = target is None and not settings.is_dry_run
        self._source = source
        self._target = target
        self._sample_limit = sample_limit
        self._mappers: dict[str, Any] = {}

    async def __aenter__(self) -> MigrationRunner:
        if self._source is None:
            self._source = AsyncMysqlSource(self.settings.validated_source_mysql_dsn())
        if self._target is None and not self.settings.is_dry_run:
            self._target = AsyncPostgres(self.settings.validated_target_postgres_dsn())
        self._mappers = dict(self._build_mappers())
        return self

    async def __aexit__(self, *exc: object) -> None:
        if self._owns_source and self._source is not None:
            await self._source.dispose()
        if self._owns_target and isinstance(self._target, AsyncPostgres):
            await self._target.dispose()

    def _build_mappers(self) -> Mapping[str, Any]:
        assert self._source is not None
        return build_default_registry(self._source, self._target)

    async def run(self, entity_keys: Sequence[str] | None = None) -> MigrationReport:
        keys = tuple(entity_keys) if entity_keys is not None else self.settings.entity_keys()
        if not keys:
            keys = (MigrationEntity.PENGUINS.value,)

        report = MigrationReport(mode=self.settings.mode.value)
        for key in keys:
            mapper = self._mappers.get(key)
            if mapper is None:
                raise MigrationError(MigrationFault.UNKNOWN_ENTITY, key)
            report.entities.append(await self._run_entity(mapper))
        return report

    async def _run_entity(self, mapper: Any) -> EntityReport:
        entity = EntityReport(entity=mapper.key, dry_run=self.settings.is_dry_run)
        async for batch in mapper.fetch_batches(batch_size=self.settings.batch_size):
            mapped_rows = [mapper.map_row(dict(row)) for row in batch]
            entity.mapped += len(mapped_rows)
            for row in mapped_rows:
                if len(entity.samples) >= self._sample_limit:
                    break
                preview = dict(mapper.preview(row))
                entity.samples.append(
                    MappedRow(
                        entity=mapper.key,
                        source_id=_source_id(row),
                        preview=preview,
                    )
                )
            if not self.settings.is_dry_run:
                entity.written += await mapper.apply_batch(mapped_rows)
        return entity


def build_default_registry(
    source: MysqlSourcePort,
    target: PostgresPort | None = None,
) -> dict[str, Any]:
    """Expose the mapper registry for tests / CLI entity discovery."""
    return {
        MigrationEntity.PENGUINS.value: PenguinMapper(source, target),
        MigrationEntity.INVENTORY.value: InventoryMapper(source, target),
        MigrationEntity.ASSETS.value: AssetsMapper(source, target),
        MigrationEntity.IGLOO_HOMES.value: IglooHomesMapper(source, target),
        MigrationEntity.IGLOO_PLACEMENTS.value: IglooPlacementsMapper(source, target),
        MigrationEntity.FRIENDSHIPS.value: FriendshipsMapper(source, target),
        MigrationEntity.AVATARS.value: AvatarsMapper(source, target),
        MigrationEntity.COINS.value: CoinsMapper(source, target),
        MigrationEntity.BANS.value: BansMapper(source, target),
        MigrationEntity.IGNORES.value: IgnoresMapper(source, target),
        MigrationEntity.FRIENDSHIP_REQUESTS.value: FriendshipRequestsMapper(
            source, target
        ),
    }
