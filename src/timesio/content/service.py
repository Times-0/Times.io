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


@dataclass
class ContentCatalogService:
    """OOP catalog service used by world boot and admin invalidate paths."""

    repository: CatalogRepository
    seed: CatalogSeedService = field(init=False)
    hydrate: CatalogHydrateService = field(init=False)
    sync: SyncDispatcher | None = None
    allocator: InternalIdAllocator = field(default_factory=InternalIdAllocator)
    _snapshot: ContentSnapshot | None = field(default=None, init=False, repr=False)

    def __post_init__(self) -> None:
        self.seed = CatalogSeedService(self.repository)
        self.hydrate = CatalogHydrateService(self.repository, allocator=self.allocator)

    @property
    def snapshot(self) -> ContentSnapshot | None:
        return self._snapshot

    async def seed_pack(self, pack: ContentPack, *, publish: bool = True) -> SeedReport:
        """Seed catalogs; remember crumb internal_id hints; optionally invalidate."""
        self.allocator.preferred.update(pack.room_catalog().internal_id_map())
        self.hydrate.allocator = self.allocator
        report = await self.seed.seed_pack(pack)
        if publish:
            await self._publish(SyncChannel.CATALOG_PLACES)
            await self._publish(SyncChannel.CATALOG_ITEMS)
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
        snapshot = await self.reload(active_only=active_only)
        self.hydrate.apply_to_world(engine, snapshot, replace=replace)
        return snapshot

    def bind_sync(self, sync: SyncDispatcher) -> None:
        """Subscribe to catalog invalidate channels (events / db_listen — not Refresh)."""
        self.sync = sync
        sync.subscribe(self._on_invalidate)

    async def _on_invalidate(self, channel: str, _payload: str) -> None:
        if channel in {
            SyncChannel.CATALOG_PLACES.value,
            SyncChannel.CATALOG_ITEMS.value,
            SyncChannel.CATALOG_ALL.value,
        }:
            await self.reload()

    async def _publish(self, channel: SyncChannel) -> None:
        if self.sync is None:
            return
        if self.sync.uses_events:
            await self.sync.publish_invalidate(channel.value)
        if self.sync.uses_db_listen:
            await self.sync.notify_db_change(channel.value)
