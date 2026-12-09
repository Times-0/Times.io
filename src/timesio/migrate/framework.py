"""Dry-run / apply migration framework (libraries-first, mapper-driven)."""

from __future__ import annotations

from collections.abc import AsyncIterator, Mapping, Sequence
from dataclasses import dataclass, field
from typing import Protocol, TypeVar

from pydantic import BaseModel, ConfigDict

RowT = TypeVar("RowT", bound=BaseModel)


class EntityMapper[RowT: BaseModel](Protocol):
    """One Timeline → Times.io entity path.

    Implementations fetch source rows, map to typed target DTOs, and optionally
    persist. Dry-run stops after mapping.
    """

    @property
    def key(self) -> str:
        """Stable entity key (e.g. ``penguins``)."""
        ...

    def map_row(self, source: dict[str, object]) -> RowT:
        """Pure map of one source dict → target DTO (testable without IO)."""
        ...

    async def fetch_batches(
        self,
        *,
        batch_size: int,
    ) -> AsyncIterator[Sequence[dict[str, object]]]:
        """Yield source row batches from Timeline MySQL (or a fake)."""
        ...

    async def apply_batch(self, rows: Sequence[RowT]) -> int:
        """Insert mapped rows into Times.io Postgres. Returns rows written."""
        ...

    def preview(self, mapped: RowT) -> Mapping[str, object]:
        """JSON-safe dry-run sample fields for one mapped row."""
        ...


class MappedRow(BaseModel):
    """Opaque mapped payload for dry-run reports (JSON-serializable)."""

    model_config = ConfigDict(extra="forbid")

    entity: str
    source_id: int | str
    preview: dict[str, object]


@dataclass(slots=True)
class MappedBatch:
    entity: str
    rows: list[MappedRow] = field(default_factory=list)

    @property
    def count(self) -> int:
        return len(self.rows)


@dataclass(slots=True)
class EntityReport:
    entity: str
    mapped: int = 0
    written: int = 0
    dry_run: bool = True
    samples: list[MappedRow] = field(default_factory=list)


@dataclass(slots=True)
class MigrationReport:
    """Aggregate outcome for one CLI / runner invocation."""

    mode: str
    entities: list[EntityReport] = field(default_factory=list)

    @property
    def total_mapped(self) -> int:
        return sum(item.mapped for item in self.entities)

    @property
    def total_written(self) -> int:
        return sum(item.written for item in self.entities)

    def summary_lines(self) -> list[str]:
        lines = [
            f"mode={self.mode}",
            f"mapped={self.total_mapped}",
            f"written={self.total_written}",
        ]
        for entity in self.entities:
            lines.append(
                f"  {entity.entity}: mapped={entity.mapped} written={entity.written}"
                f" dry_run={entity.dry_run}"
            )
        return lines
