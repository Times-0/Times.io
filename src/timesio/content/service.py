"""Content catalog façade: seed, hydrate, cache, sync invalidate (no polling)."""

from __future__ import annotations

from dataclasses import dataclass, field

from timesio.content.crumbs import ContentPack
from timesio.content.definitions import ContentSnapshot
from timesio.content.hydrate import CatalogHydrateService, InternalIdAllocator
from timesio.content.repository import CatalogRepository
from timesio.content.seed import CatalogSeedService, SeedReport
from timesio.domain.world import WorldEngine
from timesio.enums import SyncChannel
from timesio.sync import SyncDispatcher

# Snapshot reload for any catalog slice invalidate.
_SNAPSHOT_CHANNELS: frozenset[str] = frozenset(
    {
        SyncChannel.CATALOG_ALL.value,
        SyncChannel.CATALOG_PLACES.value,
        SyncChannel.CATALOG_ITEMS.value,
        SyncChannel.CATALOG_FLOORS.value,
        SyncChannel.CATALOG_FURNITURE.value,
        SyncChannel.CATALOG_IGLOO_TYPES.value,
        SyncChannel.CATALOG_LOCATIONS.value,
        SyncChannel.CATALOG_PUFFLE_TYPES.value,
        SyncChannel.CATALOG_STAMPS.value,
    }
)

# Place remount only when places (or full catalog) changed.
_PLACE_REMOUNT_CHANNELS: frozenset[str] = frozenset(
    {
        SyncChannel.CATALOG_ALL.value,
        SyncChannel.CATALOG_PLACES.value,
    }
)


@dataclass
class ContentCatalogService:
    """OOP catalog service used by world boot and admin invalidate paths."""

    repository: CatalogRepository
    seed: CatalogSeedService = field(init=False)
    hydrate: CatalogHydrateService = field(init=False)
    sync: SyncDispatcher | None = None
    allocator: InternalIdAllocator = field(default_factory=InternalIdAllocator)
    _snapshot: ContentSnapshot | None = field(default=None, init=False, repr=False)
    _engine: WorldEngine | None = field(default=None, init=False, repr=False)

    def __post_init__(self) -> None:
        self.seed = CatalogSeedService(self.repository)
        self.hydrate = CatalogHydrateService(self.repository, allocator=self.allocator)

    @property
    def snapshot(self) -> ContentSnapshot | None:
        return self._snapshot

    @property
    def bound_engine(self) -> WorldEngine | None:
        return self._engine

    async def seed_pack(self, pack: ContentPack, *, publish: bool = True) -> SeedReport:
        """Seed catalogs; remember crumb internal_id hints; optionally invalidate."""
        self.allocator.preferred.update(pack.room_catalog().internal_id_map())
        self.hydrate.allocator = self.allocator
        report = await self.seed.seed_pack(pack)
        if publish:
            if report.places:
                await self._publish(SyncChannel.CATALOG_PLACES)
            if report.items:
                await self._publish(SyncChannel.CATALOG_ITEMS)
            if report.floors:
                await self._publish(SyncChannel.CATALOG_FLOORS)
            if report.furniture:
                await self._publish(SyncChannel.CATALOG_FURNITURE)
            if report.igloo_types:
                await self._publish(SyncChannel.CATALOG_IGLOO_TYPES)
            if report.locations:
                await self._publish(SyncChannel.CATALOG_LOCATIONS)
            if report.puffle_types:
                await self._publish(SyncChannel.CATALOG_PUFFLE_TYPES)
            if report.stamp_categories or report.stamps:
                await self._publish(SyncChannel.CATALOG_STAMPS)
        return report

    async def reload(self, *, active_only: bool = True) -> ContentSnapshot:
        """Hydrate a fresh snapshot from SoR into the in-process cache."""
        self._snapshot = await self.hydrate.hydrate(active_only=active_only)
        return self._snapshot

    async def hydrate_world(
        self,
        engine: WorldEngine,
        *,
        replace: bool = True,
        active_only: bool = True,
    ) -> ContentSnapshot:
        """Reload catalogs and apply place rooms onto ``engine``."""
        self.bind_world(engine)
        snapshot = await self.reload(active_only=active_only)
        self.hydrate.apply_to_world(engine, snapshot, replace=replace)
        return snapshot

    def bind_world(self, engine: WorldEngine) -> None:
        """Remember the live world so catalog invalidate can remount places."""
        self._engine = engine

    def bind_sync(self, sync: SyncDispatcher) -> None:
        """Subscribe to catalog invalidate channels (events / db_listen — not Refresh)."""
        self.sync = sync
        sync.subscribe(self._on_invalidate)

    async def request_invalidate(
        self,
        channel: SyncChannel = SyncChannel.CATALOG_ALL,
    ) -> None:
        """Admin/API trigger: push catalog invalidate (events / db_listen — not Refresh)."""
        await self._publish(channel)

    def remount_places(self, *, replace: bool = True) -> bool:
        """Apply the cached place snapshot onto the bound world engine.

        Returns ``True`` when a remount ran. Safe while players are attached:
        ``WorldEngine.hydrate_places`` merges definitions in place.
        """
        engine = self._engine
        snapshot = self._snapshot
        if engine is None or snapshot is None:
            return False
        if engine.furniture is not None:
            engine.furniture.bind_catalog(snapshot.furniture)
        if engine.igloo_inventory is not None:
            engine.igloo_inventory.bind_floors(snapshot.floors)
            engine.igloo_inventory.bind_igloo_types(snapshot.igloo_types)
            engine.igloo_inventory.bind_locations(snapshot.locations)
        if engine.inventory is not None:
            engine.inventory.bind_catalog(snapshot.items)
        if engine.stamps is not None:
            engine.stamps.bind_catalog(snapshot.stamps)
        if not snapshot.rooms:
            return False
        engine.hydrate_places(snapshot.rooms, replace=replace)
        return True

    async def _on_invalidate(self, channel: str, _payload: str) -> None:
        if channel not in _SNAPSHOT_CHANNELS:
            return
        await self.reload()
        engine = self._engine
        snapshot = self._snapshot
        if engine is not None and snapshot is not None:
            if engine.furniture is not None:
                engine.furniture.bind_catalog(snapshot.furniture)
            if engine.igloo_inventory is not None:
                engine.igloo_inventory.bind_floors(snapshot.floors)
                engine.igloo_inventory.bind_igloo_types(snapshot.igloo_types)
                engine.igloo_inventory.bind_locations(snapshot.locations)
            if engine.inventory is not None:
                engine.inventory.bind_catalog(snapshot.items)
            if engine.stamps is not None:
                engine.stamps.bind_catalog(snapshot.stamps)
        if channel in _PLACE_REMOUNT_CHANNELS:
            self.remount_places(replace=True)

    async def _publish(self, channel: SyncChannel) -> None:
        if self.sync is None:
            return
        if self.sync.uses_events:
            await self.sync.publish_invalidate(channel.value)
        if self.sync.uses_db_listen:
            await self.sync.notify_db_change(channel.value)
