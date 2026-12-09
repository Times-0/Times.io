"""Orchestrate registered entity mappers under dry-run or apply mode."""

from __future__ import annotations

from collections.abc import Mapping, Sequence

from timesio.enums import MigrationEntity
from timesio.infra.postgres import AsyncPostgres, PostgresPort
from timesio.migrate.config import MigrationSettings
from timesio.migrate.errors import MigrationError, MigrationFault
from timesio.migrate.framework import EntityReport, MappedRow, MigrationReport
from timesio.migrate.mappers.penguins import PenguinMapper
from timesio.migrate.source import AsyncMysqlSource, MysqlSourcePort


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
        self._mappers: dict[str, PenguinMapper] = {}

    async def __aenter__(self) -> MigrationRunner:
        if self._source is None:
            self._source = AsyncMysqlSource(self.settings.validated_source_mysql_dsn())
        if self._target is None and not self.settings.is_dry_run:
            self._target = AsyncPostgres(self.settings.validated_target_postgres_dsn())
        self._mappers = self._build_mappers()
        return self

    async def __aexit__(self, *exc: object) -> None:
        if self._owns_source and self._source is not None:
            await self._source.dispose()
        if self._owns_target and isinstance(self._target, AsyncPostgres):
            await self._target.dispose()

    def _build_mappers(self) -> dict[str, PenguinMapper]:
        assert self._source is not None
        registry: dict[str, PenguinMapper] = {
            MigrationEntity.PENGUINS.value: PenguinMapper(self._source, self._target),
        }
        return registry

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

    async def _run_entity(self, mapper: PenguinMapper) -> EntityReport:
        entity = EntityReport(entity=mapper.key, dry_run=self.settings.is_dry_run)
        async for batch in mapper.fetch_batches(batch_size=self.settings.batch_size):
            mapped_rows = [mapper.map_row(dict(row)) for row in batch]
            entity.mapped += len(mapped_rows)
            for row in mapped_rows:
                if len(entity.samples) >= self._sample_limit:
                    break
                preview = dict(mapper.preview(row))
                entity.samples.append(
                    MappedRow(entity=mapper.key, source_id=row.id, preview=preview)
                )
            if not self.settings.is_dry_run:
                entity.written += await mapper.apply_batch(mapped_rows)
        return entity


def build_default_registry(
    source: MysqlSourcePort,
    target: PostgresPort | None = None,
) -> Mapping[str, PenguinMapper]:
    """Expose the scaffold registry for tests / future CLI entity discovery."""
    return {MigrationEntity.PENGUINS.value: PenguinMapper(source, target)}
