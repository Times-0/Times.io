"""Stamp-book cover domain: theme + stamp/flag/award placements."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, field
from typing import Protocol

from sqlalchemy import delete, select
from sqlalchemy.dialects.postgresql import insert as pg_insert

from timesio.domain.inventory import InventoryService
from timesio.domain.stamp import StampService
from timesio.enums import ItemKind, StampCoverPlacementKind
from timesio.errors import DomainError, WireError
from timesio.infra.models.stamp import (
    StampBookCover,
    StampBookCoverItem,
    StampBookCoverStamp,
)
from timesio.infra.postgres import PostgresPort

# Clean-room ranges from MIT Houdini ``st#ssbcd`` validation.
COVER_COLOR_MIN = 1
COVER_COLOR_MAX = 6
COVER_HIGHLIGHT_MIN = 1
COVER_HIGHLIGHT_MAX = 18
COVER_PATTERN_MIN = 0
COVER_PATTERN_MAX = 6
COVER_ICON_MIN = 1
COVER_ICON_MAX = 6
COVER_MAX_PLACEMENTS = 10
COVER_POS_MIN = 0
COVER_POS_MAX = 600
COVER_ROTATION_MIN = 0
COVER_ROTATION_MAX = 360
COVER_DEPTH_MIN = 0
COVER_DEPTH_MAX = 100

DEFAULT_COVER_COLOR = 1
DEFAULT_COVER_HIGHLIGHT = 1
DEFAULT_COVER_PATTERN = 0
DEFAULT_COVER_ICON = 1


class StampCoverError(DomainError):
    """Stamp-book cover failure with an optional wire mapping."""

    def __init__(self, message: str, *, wire: WireError | None = None) -> None:
        self.wire = wire
        super().__init__(message)


@dataclass(frozen=True, slots=True)
class StampCoverPlacement:
    """One cover token: stamp (0), flag/pin (1), or award (2)."""

    kind: StampCoverPlacementKind
    ref_id: int
    x: int = 0
    y: int = 0
    rotation: int = 0
    depth: int = 0


@dataclass(frozen=True, slots=True)
class StampBookCoverState:
    """Full cover snapshot for ``gsbcd`` / ``ssbcd``."""

    penguin_id: int
    color: int = DEFAULT_COVER_COLOR
    highlight: int = DEFAULT_COVER_HIGHLIGHT
    pattern: int = DEFAULT_COVER_PATTERN
    icon: int = DEFAULT_COVER_ICON
    placements: tuple[StampCoverPlacement, ...] = ()


class StampCoverStore(Protocol):
    """Persistence port for stamp-book cover theme + placements."""

    async def get(self, penguin_id: int) -> StampBookCoverState: ...

    async def replace(
        self,
        penguin_id: int,
        *,
        color: int,
        highlight: int,
        pattern: int,
        icon: int,
        placements: Sequence[StampCoverPlacement],
    ) -> StampBookCoverState: ...


def _default_state(penguin_id: int) -> StampBookCoverState:
    return StampBookCoverState(penguin_id=penguin_id)


def _sorted_placements(
    placements: Sequence[StampCoverPlacement],
) -> tuple[StampCoverPlacement, ...]:
    return tuple(
        sorted(
            placements,
            key=lambda row: (row.depth, int(row.kind), row.ref_id),
        )
    )


@dataclass
class MemoryStampCoverStore:
    """Process-local cover store for unit tests and early scaffolding."""

    covers: dict[int, StampBookCoverState] = field(default_factory=dict)

    async def get(self, penguin_id: int) -> StampBookCoverState:
        return self.covers.get(penguin_id, _default_state(penguin_id))

    async def replace(
        self,
        penguin_id: int,
        *,
        color: int,
        highlight: int,
        pattern: int,
        icon: int,
        placements: Sequence[StampCoverPlacement],
    ) -> StampBookCoverState:
        state = StampBookCoverState(
            penguin_id=penguin_id,
            color=color,
            highlight=highlight,
            pattern=pattern,
            icon=icon,
            placements=_sorted_placements(placements),
        )
        self.covers[penguin_id] = state
        return state


@dataclass
class PostgresStampCoverStore:
    """Postgres-backed stamp-book cover theme + stamp/item placements."""

    postgres: PostgresPort

    async def get(self, penguin_id: int) -> StampBookCoverState:
        theme_stmt = select(StampBookCover).where(StampBookCover.penguin_id == penguin_id)
        stamp_stmt = select(StampBookCoverStamp).where(
            StampBookCoverStamp.penguin_id == penguin_id
        )
        item_stmt = select(StampBookCoverItem).where(
            StampBookCoverItem.penguin_id == penguin_id
        )
        async with self.postgres.session() as session:
            theme = (await session.scalars(theme_stmt)).first()
            stamp_rows = list((await session.scalars(stamp_stmt)).all())
            item_rows = list((await session.scalars(item_stmt)).all())

        placements: list[StampCoverPlacement] = [
            StampCoverPlacement(
                kind=StampCoverPlacementKind.STAMP,
                ref_id=int(row.stamp_id),
                x=int(row.x),
                y=int(row.y),
                rotation=int(row.rotation),
                depth=int(row.depth),
            )
            for row in stamp_rows
        ]
        # Item kind (flag vs award) is resolved by the service using inventory catalog.
        for row in item_rows:
            placements.append(
                StampCoverPlacement(
                    kind=StampCoverPlacementKind.FLAG,
                    ref_id=int(row.item_id),
                    x=int(row.x),
                    y=int(row.y),
                    rotation=int(row.rotation),
                    depth=int(row.depth),
                )
            )

        if theme is None:
            return StampBookCoverState(
                penguin_id=penguin_id,
                placements=_sorted_placements(placements),
            )
        return StampBookCoverState(
            penguin_id=penguin_id,
            color=int(theme.color),
            highlight=int(theme.highlight),
            pattern=int(theme.pattern),
            icon=int(theme.icon),
            placements=_sorted_placements(placements),
        )

    async def replace(
        self,
        penguin_id: int,
        *,
        color: int,
        highlight: int,
        pattern: int,
        icon: int,
        placements: Sequence[StampCoverPlacement],
    ) -> StampBookCoverState:
        stamp_rows = [
            p for p in placements if p.kind is StampCoverPlacementKind.STAMP
        ]
        item_rows = [
            p
            for p in placements
            if p.kind in (StampCoverPlacementKind.FLAG, StampCoverPlacementKind.AWARD)
        ]
        async with self.postgres.session() as session, session.begin():
            await session.execute(
                delete(StampBookCoverStamp).where(
                    StampBookCoverStamp.penguin_id == penguin_id
                )
            )
            await session.execute(
                delete(StampBookCoverItem).where(
                    StampBookCoverItem.penguin_id == penguin_id
                )
            )
            upsert = (
                pg_insert(StampBookCover)
                .values(
                    penguin_id=penguin_id,
                    color=color,
                    highlight=highlight,
                    pattern=pattern,
                    icon=icon,
                )
                .on_conflict_do_update(
                    index_elements=["penguin_id"],
                    set_={
                        "color": color,
                        "highlight": highlight,
                        "pattern": pattern,
                        "icon": icon,
                    },
                )
            )
            await session.execute(upsert)
            for row in stamp_rows:
                session.add(
                    StampBookCoverStamp(
                        penguin_id=penguin_id,
                        stamp_id=row.ref_id,
                        x=row.x,
                        y=row.y,
                        rotation=row.rotation,
                        depth=row.depth,
                    )
                )
            for row in item_rows:
                session.add(
                    StampBookCoverItem(
                        penguin_id=penguin_id,
                        item_id=row.ref_id,
                        x=row.x,
                        y=row.y,
                        rotation=row.rotation,
                        depth=row.depth,
                    )
                )
        return StampBookCoverState(
            penguin_id=penguin_id,
            color=color,
            highlight=highlight,
            pattern=pattern,
            icon=icon,
            placements=_sorted_placements(placements),
        )


def _theme_in_range(*, color: int, highlight: int, pattern: int, icon: int) -> bool:
    return (
        COVER_COLOR_MIN <= color <= COVER_COLOR_MAX
        and COVER_HIGHLIGHT_MIN <= highlight <= COVER_HIGHLIGHT_MAX
        and COVER_PATTERN_MIN <= pattern <= COVER_PATTERN_MAX
        and COVER_ICON_MIN <= icon <= COVER_ICON_MAX
    )


def _placement_geometry_ok(placement: StampCoverPlacement) -> bool:
    return (
        COVER_POS_MIN <= placement.x <= COVER_POS_MAX
        and COVER_POS_MIN <= placement.y <= COVER_POS_MAX
        and COVER_ROTATION_MIN <= placement.rotation <= COVER_ROTATION_MAX
        and COVER_DEPTH_MIN <= placement.depth <= COVER_DEPTH_MAX
    )


@dataclass
class StampCoverService:
    """Domain façade: load / replace stamp-book cover with ownership checks."""

    store: StampCoverStore = field(default_factory=MemoryStampCoverStore)
    stamps: StampService | None = None
    inventory: InventoryService | None = None

    def bind_stamps(self, stamps: StampService) -> None:
        self.stamps = stamps

    def bind_inventory(self, inventory: InventoryService) -> None:
        self.inventory = inventory

    async def get(self, penguin_id: int) -> StampBookCoverState:
        state = await self.store.get(penguin_id)
        return await self._with_resolved_item_kinds(state)

    async def set_cover(
        self,
        penguin_id: int,
        *,
        color: int,
        highlight: int,
        pattern: int,
        icon: int,
        placements: Sequence[StampCoverPlacement],
    ) -> StampBookCoverState:
        """Replace cover theme + placements; raise on invalid / unauthorized tokens."""
        if not _theme_in_range(
            color=color, highlight=highlight, pattern=pattern, icon=icon
        ):
            raise StampCoverError("cover theme out of range")
        if len(placements) > COVER_MAX_PLACEMENTS:
            raise StampCoverError("too many cover placements")

        seen_stamps: set[int] = set()
        seen_items: set[int] = set()
        normalized: list[StampCoverPlacement] = []

        for raw in placements:
            try:
                kind = StampCoverPlacementKind(int(raw.kind))
            except ValueError as exc:
                raise StampCoverError(f"unknown cover kind {raw.kind}") from exc
            if not _placement_geometry_ok(raw):
                raise StampCoverError("cover placement geometry out of range")

            if kind is StampCoverPlacementKind.STAMP:
                if raw.ref_id in seen_stamps:
                    raise StampCoverError(f"duplicate cover stamp {raw.ref_id}")
                seen_stamps.add(raw.ref_id)
                if self.stamps is None or not await self.stamps.has_stamp(
                    penguin_id, raw.ref_id
                ):
                    raise StampCoverError(
                        f"stamp {raw.ref_id} not earned",
                        wire=WireError.ITEM_NOT_FOUND,
                    )
            elif kind in (StampCoverPlacementKind.FLAG, StampCoverPlacementKind.AWARD):
                if raw.ref_id in seen_items:
                    raise StampCoverError(f"duplicate cover item {raw.ref_id}")
                seen_items.add(raw.ref_id)
                await self._require_cover_item(penguin_id, kind, raw.ref_id)
            else:
                raise StampCoverError(f"unsupported cover kind {kind}")

            normalized.append(
                StampCoverPlacement(
                    kind=kind,
                    ref_id=raw.ref_id,
                    x=raw.x,
                    y=raw.y,
                    rotation=raw.rotation,
                    depth=raw.depth,
                )
            )

        return await self.store.replace(
            penguin_id,
            color=color,
            highlight=highlight,
            pattern=pattern,
            icon=icon,
            placements=normalized,
        )

    async def _require_cover_item(
        self,
        penguin_id: int,
        kind: StampCoverPlacementKind,
        item_id: int,
    ) -> None:
        if self.inventory is None:
            raise StampCoverError(
                f"inventory unavailable for cover item {item_id}",
                wire=WireError.ITEM_NOT_FOUND,
            )
        crumb = self.inventory.item(item_id)
        expected = (
            ItemKind.FLAG if kind is StampCoverPlacementKind.FLAG else ItemKind.AWARD
        )
        if crumb is None or not crumb.is_active or crumb.kind is not expected:
            raise StampCoverError(
                f"cover item {item_id} kind mismatch",
                wire=WireError.ITEM_NOT_FOUND,
            )
        if not await self.inventory.owns(penguin_id, item_id):
            raise StampCoverError(
                f"cover item {item_id} not owned",
                wire=WireError.ITEM_NOT_FOUND,
            )

    async def _with_resolved_item_kinds(
        self,
        state: StampBookCoverState,
    ) -> StampBookCoverState:
        """Re-tag stored item placements as FLAG vs AWARD using inventory catalog."""
        if self.inventory is None or not state.placements:
            return state
        resolved: list[StampCoverPlacement] = []
        for row in state.placements:
            if row.kind is StampCoverPlacementKind.STAMP:
                resolved.append(row)
                continue
            crumb = self.inventory.item(row.ref_id)
            kind = StampCoverPlacementKind.FLAG
            if crumb is not None and crumb.kind is ItemKind.AWARD:
                kind = StampCoverPlacementKind.AWARD
            elif crumb is not None and crumb.kind is ItemKind.FLAG:
                kind = StampCoverPlacementKind.FLAG
            resolved.append(
                StampCoverPlacement(
                    kind=kind,
                    ref_id=row.ref_id,
                    x=row.x,
                    y=row.y,
                    rotation=row.rotation,
                    depth=row.depth,
                )
            )
        return StampBookCoverState(
            penguin_id=state.penguin_id,
            color=state.color,
            highlight=state.highlight,
            pattern=state.pattern,
            icon=state.icon,
            placements=_sorted_placements(resolved),
        )


__all__ = [
    "COVER_MAX_PLACEMENTS",
    "DEFAULT_COVER_COLOR",
    "DEFAULT_COVER_HIGHLIGHT",
    "DEFAULT_COVER_ICON",
    "DEFAULT_COVER_PATTERN",
    "MemoryStampCoverStore",
    "PostgresStampCoverStore",
    "StampBookCoverState",
    "StampCoverError",
    "StampCoverPlacement",
    "StampCoverService",
    "StampCoverStore",
]
