"""Hydrate runtime RoomDefinition / content snapshot from catalog SoR."""

from __future__ import annotations

from dataclasses import dataclass, field

from timesio.content.definitions import ContentSnapshot, PlaceDefinition
from timesio.content.repository import CatalogRepository
from timesio.domain.room import RoomDefinition, RoomService
from timesio.domain.world import WorldEngine


@dataclass(slots=True)
class InternalIdAllocator:
    """Map catalog ``ext_id`` → live ``internal_id`` for a single instance.

    Preference: do not invent a second id for one place object; use a preferred
    crumb hint when present, otherwise ``internal_id == ext_id``.
    """

    preferred: dict[int, int] = field(default_factory=dict)

    def allocate(self, ext_id: int) -> int:
        return self.preferred.get(ext_id, ext_id)

    @classmethod
    def from_ext_map(cls, mapping: dict[int, int] | None) -> InternalIdAllocator:
        return cls(preferred=dict(mapping or {}))


@dataclass
class CatalogHydrateService:
    """Load catalog rows and build RoomDefinition / ContentSnapshot."""

    repository: CatalogRepository
    allocator: InternalIdAllocator = field(default_factory=InternalIdAllocator)

    async def hydrate(self, *, active_only: bool = True) -> ContentSnapshot:
        places = await self.repository.list_places(active_only=active_only)
        rooms = tuple(self.room_definition(place) for place in places)
        return ContentSnapshot(
            rooms=rooms,
            places=tuple(places),
            items=tuple(await self.repository.list_items(active_only=active_only)),
            floors=tuple(await self.repository.list_floors(active_only=active_only)),
            furniture=tuple(await self.repository.list_furniture(active_only=active_only)),
            igloo_types=tuple(await self.repository.list_igloo_types(active_only=active_only)),
            locations=tuple(await self.repository.list_locations(active_only=active_only)),
            puffle_types=tuple(await self.repository.list_puffle_types(active_only=active_only)),
            stamp_categories=tuple(await self.repository.list_stamp_categories()),
            stamps=tuple(await self.repository.list_stamps(active_only=active_only)),
        )

    def room_definition(self, place: PlaceDefinition) -> RoomDefinition:
        return place.to_room_definition(self.allocator.allocate(place.ext_id))

    def apply_rooms(
        self,
        rooms: RoomService,
        definitions: list[RoomDefinition] | tuple[RoomDefinition, ...],
        *,
        replace: bool = False,
    ) -> RoomService:
        """Register hydrated rooms onto a RoomService (optionally replace maps)."""
        target = RoomService() if replace else rooms
        for definition in definitions:
            target.register(definition)
        return target

    def apply_to_world(
        self,
        engine: WorldEngine,
        snapshot: ContentSnapshot,
        *,
        replace: bool = True,
    ) -> WorldEngine:
        """Wire hydrated place rooms + furniture/item catalogs into a WorldEngine."""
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
            return engine
        engine.hydrate_places(snapshot.rooms, replace=replace)
        return engine
