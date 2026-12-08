"""Catalog seed (crumbs → SoR) and hydrate (SoR → RoomDefinition / content)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from pydantic import ValidationError

from timesio.content import (
    CatalogHydrateService,
    CatalogSeedService,
    ContentCatalogService,
    ContentPack,
    FloorCrumb,
    FurnitureTypeCrumb,
    IglooTypeCrumb,
    InternalIdAllocator,
    ItemCrumb,
    MemoryCatalogRepository,
    PlaceDefinition,
    PuffleTypeCrumb,
    RoomCrumb,
    StampCategoryCrumb,
    StampCrumb,
)
from timesio.domain.player import PlayerRuntime
from timesio.domain.session import memory_session
from timesio.domain.world import WorldEngine
from timesio.enums import ItemKind, RoomKind, StampDifficulty, SyncChannel, SyncMode
from timesio.sync import SyncDispatcher


def _sample_pack() -> ContentPack:
    return ContentPack(
        rooms=(
            RoomCrumb(internal_id=1, ext_id=100, name="town"),
            RoomCrumb(
                internal_id=3,
                ext_id=200,
                name="vip",
                member_only=True,
                max_users=40,
                required_item=101,
            ),
            RoomCrumb(
                internal_id=900,
                ext_id=900,
                name="match_stub",
                kind=RoomKind.MATCH_ARENA,
                max_users=4,
            ),
        ),
        items=(
            ItemCrumb(id=101, name="VIP Pass", kind=ItemKind.AWARD, cost=0),
            ItemCrumb(id=102, name="Blue", kind=ItemKind.COLOR, cost=20, is_active=False),
        ),
        floors=(FloorCrumb(id=1, name="Default Floor", cost=0),),
        furniture=(FurnitureTypeCrumb(id=10, name="Chair", cost=50, max_quantity=20),),
        igloo_types=(IglooTypeCrumb(id=1, name="Basic Igloo", cost=0),),
        puffle_types=(PuffleTypeCrumb(id=1, name="Blue Puffle", cost=800, max_health=100),),
        stamp_categories=(StampCategoryCrumb(id=1, name="Activities", sort_order=1),),
        stamps=(
            StampCrumb(
                id=5,
                category_id=1,
                name="First Join",
                difficulty=StampDifficulty.EASY,
            ),
        ),
    )


@pytest.mark.asyncio
async def test_seed_pack_upserts_all_catalog_slices() -> None:
    repo = MemoryCatalogRepository()
    report = await CatalogSeedService(repo).seed_pack(_sample_pack())
    assert report.total == 11
    assert report.places == 3
    assert report.items == 2
    assert report.floors == 1
    assert report.furniture == 1
    assert report.igloo_types == 1
    assert report.puffle_types == 1
    assert report.stamp_categories == 1
    assert report.stamps == 1

    places = await repo.list_places()
    assert [p.ext_id for p in places] == [100, 200, 900]
    vip = next(p for p in places if p.ext_id == 200)
    assert vip.member_only is True
    assert vip.required_item == 101
    assert vip.max_users == 40

    # Room crumb internal_id is not a place column
    assert all(isinstance(p, PlaceDefinition) for p in places)


@pytest.mark.asyncio
async def test_seed_is_idempotent_upsert() -> None:
    repo = MemoryCatalogRepository()
    seed = CatalogSeedService(repo)
    pack = _sample_pack()
    await seed.seed_pack(pack)
    updated = ContentPack(
        rooms=(RoomCrumb(internal_id=1, ext_id=100, name="Town Center", max_users=90),),
        items=(ItemCrumb(id=101, name="VIP Pass+", kind=ItemKind.AWARD, cost=5),),
    )
    await seed.seed_pack(updated)
    places = await repo.list_places()
    town = next(p for p in places if p.ext_id == 100)
    assert town.name == "Town Center"
    assert town.max_users == 90
    items = await repo.list_items(active_only=False)
    assert next(i for i in items if i.id == 101).cost == 5


@pytest.mark.asyncio
async def test_hydrate_builds_room_definitions_with_internal_ids() -> None:
    repo = MemoryCatalogRepository()
    pack = _sample_pack()
    await CatalogSeedService(repo).seed_pack(pack)
    allocator = InternalIdAllocator.from_ext_map(pack.room_catalog().internal_id_map())
    snapshot = await CatalogHydrateService(repo, allocator=allocator).hydrate()

    assert [r.ext_id for r in snapshot.rooms] == [100, 200, 900]
    assert [r.internal_id for r in snapshot.rooms] == [1, 3, 900]
    # Inactive item excluded by default
    assert [i.id for i in snapshot.items] == [101]
    assert snapshot.floors[0].name == "Default Floor"
    assert snapshot.stamps[0].category_id == 1
    assert snapshot.item_by_id()[101].kind is ItemKind.AWARD


@pytest.mark.asyncio
async def test_hydrate_defaults_internal_id_to_ext_id() -> None:
    repo = MemoryCatalogRepository()
    await repo.upsert_places(
        [PlaceDefinition(ext_id=100, name="town", kind=RoomKind.PLACE, max_users=80)]
    )
    snapshot = await CatalogHydrateService(repo).hydrate()
    assert snapshot.rooms[0].internal_id == 100
    assert snapshot.rooms[0].ext_id == 100


@pytest.mark.asyncio
async def test_hydrate_world_registers_rooms_and_join_works() -> None:
    repo = MemoryCatalogRepository()
    pack = _sample_pack()
    catalogs = ContentCatalogService(
        repository=repo,
        allocator=InternalIdAllocator.from_ext_map(pack.room_catalog().internal_id_map()),
    )
    await catalogs.seed_pack(pack, publish=False)

    engine = WorldEngine(world_id="1", capacity=50, seed_builtin_places=False)
    assert engine.rooms.get_by_ext(100) is None
    snapshot = await catalogs.hydrate_world(engine)
    assert snapshot.rooms
    assert engine.rooms.get_by_ext(100) is not None
    assert engine.rooms.get_by_ext(100).internal_id == 1

    session = memory_session("s")
    await engine.attach_session(session, PlayerRuntime(penguin_id=7, nickname="seven"))
    packets = await engine.join_server(session)
    assert any(p.startswith("%xt%jr%1%100%") for p in packets)


@pytest.mark.asyncio
async def test_content_pack_from_json_and_path(tmp_path: Path) -> None:
    payload = {
        "rooms": [{"internal_id": 1, "ext_id": 100, "name": "town"}],
        "items": [{"id": 1, "name": "Blue", "kind": "color", "cost": 20}],
        "floors": [],
        "furniture": [],
        "igloo_types": [],
        "puffle_types": [],
        "stamp_categories": [{"id": 1, "name": "Act", "sort_order": 0}],
        "stamps": [{"id": 9, "category_id": 1, "name": "Hi", "difficulty": "easy"}],
    }
    raw = json.dumps(payload)
    pack = ContentPack.from_json(raw)
    assert pack.rooms[0].ext_id == 100
    assert pack.items[0].kind is ItemKind.COLOR

    path = tmp_path / "pack.json"
    path.write_text(raw, encoding="utf-8")
    loaded = ContentPack.from_path(path)
    assert loaded.stamps[0].id == 9


def test_stamp_catalog_rejects_missing_category() -> None:
    with pytest.raises(ValidationError):
        ContentPack(
            stamp_categories=(),
            stamps=(StampCrumb(id=1, category_id=99, name="orphan"),),
        )


@pytest.mark.asyncio
async def test_sync_invalidate_reloads_snapshot_without_polling() -> None:
    repo = MemoryCatalogRepository()
    sync = SyncDispatcher(mode=SyncMode.BOTH)
    catalogs = ContentCatalogService(repository=repo, sync=sync)
    catalogs.bind_sync(sync)
    await sync.start()

    await catalogs.seed_pack(
        ContentPack(rooms=(RoomCrumb(internal_id=1, ext_id=100, name="town"),)),
        publish=True,
    )
    # Seed publish fans out invalidate → reload (events + db_listen for BOTH).
    assert catalogs.snapshot is not None
    assert catalogs.snapshot.rooms[0].name == "town"
    assert SyncChannel.CATALOG_PLACES.value in {e.channel for e in sync.events()}

    await repo.upsert_places(
        [PlaceDefinition(ext_id=100, name="Town Hall", kind=RoomKind.PLACE, max_users=80)]
    )
    await sync.notify_db_change(SyncChannel.CATALOG_PLACES.value)
    assert catalogs.snapshot is not None
    assert catalogs.snapshot.rooms[0].name == "Town Hall"


@pytest.mark.asyncio
async def test_sync_invalidate_remounts_live_rooms_while_players_attached() -> None:
    """Invalidate must update WorldEngine rooms — not only the snapshot cache."""
    repo = MemoryCatalogRepository()
    sync = SyncDispatcher(mode=SyncMode.DB_LISTEN)
    catalogs = ContentCatalogService(
        repository=repo,
        sync=sync,
        allocator=InternalIdAllocator.from_ext_map({100: 1, 110: 2}),
    )
    catalogs.bind_sync(sync)
    await sync.start()

    await catalogs.seed_pack(
        ContentPack(
            rooms=(
                RoomCrumb(internal_id=1, ext_id=100, name="town", max_users=80),
                RoomCrumb(internal_id=2, ext_id=110, name="coffee", max_users=80),
            )
        ),
        publish=False,
    )
    engine = WorldEngine(world_id="1", capacity=50, seed_builtin_places=False)
    await catalogs.hydrate_world(engine)
    assert catalogs.bound_engine is engine

    session = memory_session("s")
    player = PlayerRuntime(penguin_id=7, nickname="seven")
    await engine.attach_session(session, player)
    await engine.rooms.join(session, 100, x=10, y=20)
    room_before = engine.rooms.get_by_ext(100)
    assert room_before is not None
    assert 7 in room_before.occupants
    assert room_before.definition.name == "town"
    assert room_before.definition.max_users == 80

    await repo.upsert_places(
        [
            PlaceDefinition(
                ext_id=100,
                name="Town Hall",
                kind=RoomKind.PLACE,
                max_users=120,
            ),
            PlaceDefinition(
                ext_id=110,
                name="coffee",
                kind=RoomKind.PLACE,
                max_users=80,
            ),
            PlaceDefinition(
                ext_id=200,
                name="vip",
                kind=RoomKind.PLACE,
                max_users=40,
                member_only=True,
            ),
        ]
    )
    await sync.notify_db_change(SyncChannel.CATALOG_PLACES.value)

    assert catalogs.snapshot is not None
    assert catalogs.snapshot.rooms[0].name == "Town Hall"
    room_after = engine.rooms.get_by_ext(100)
    assert room_after is room_before  # same live Room instance
    assert room_after.definition.name == "Town Hall"
    assert room_after.definition.max_users == 120
    assert room_after.internal_id == 1  # live internal_id preserved
    assert 7 in room_after.occupants
    assert player.room_id == 1
    assert engine.rooms.get_by_ext(200) is not None


@pytest.mark.asyncio
async def test_seed_pack_publishes_all_nonempty_catalog_channels() -> None:
    repo = MemoryCatalogRepository()
    sync = SyncDispatcher(mode=SyncMode.EVENTS)
    catalogs = ContentCatalogService(repository=repo, sync=sync)
    catalogs.bind_sync(sync)
    await sync.start()
    await catalogs.seed_pack(_sample_pack(), publish=True)
    channels = {e.channel for e in sync.events()}
    assert SyncChannel.CATALOG_PLACES.value in channels
    assert SyncChannel.CATALOG_ITEMS.value in channels
    assert SyncChannel.CATALOG_FLOORS.value in channels
    assert SyncChannel.CATALOG_FURNITURE.value in channels
    assert SyncChannel.CATALOG_IGLOO_TYPES.value in channels
    assert SyncChannel.CATALOG_PUFFLE_TYPES.value in channels
    assert SyncChannel.CATALOG_STAMPS.value in channels


@pytest.mark.asyncio
async def test_world_engine_place_definitions_skip_builtin_seed() -> None:
    engine = WorldEngine(
        world_id="1",
        capacity=10,
        place_definitions=(
            PlaceDefinition(ext_id=50, name="dock", kind=RoomKind.PLACE).to_room_definition(5),
        ),
        seed_builtin_waddles=False,
    )
    assert engine.rooms.get_by_ext(50) is not None
    assert engine.rooms.get_by_ext(100) is None


@pytest.mark.asyncio
async def test_hydrate_places_merges_while_players_attached() -> None:
    engine = WorldEngine(world_id="1", capacity=10, seed_builtin_waddles=False)
    session = memory_session("s")
    player = PlayerRuntime(penguin_id=1, nickname="a")
    await engine.attach_session(session, player)
    await engine.rooms.join(session, 100)
    town = engine.rooms.get_by_ext(100)
    assert town is not None
    coffee = engine.rooms.get_by_ext(110)
    assert coffee is not None

    engine.hydrate_places(
        [
            PlaceDefinition(ext_id=100, name="Town Hall", max_users=99).to_room_definition(1),
            PlaceDefinition(ext_id=300, name="plaza").to_room_definition(30),
        ],
        replace=True,
    )
    assert engine.rooms.get_by_ext(100) is town
    assert town.definition.name == "Town Hall"
    assert town.definition.max_users == 99
    assert 1 in town.occupants
    assert engine.rooms.get_by_ext(300) is not None
    # Empty coffee dropped; occupied town kept even if only listed places differ
    assert engine.rooms.get_by_ext(110) is None


@pytest.mark.asyncio
async def test_merge_keeps_occupied_place_missing_from_catalog() -> None:
    engine = WorldEngine(
        world_id="1",
        capacity=10,
        seed_builtin_places=False,
        seed_builtin_waddles=False,
    )
    engine.hydrate_places(
        [
            PlaceDefinition(ext_id=100, name="town").to_room_definition(1),
            PlaceDefinition(ext_id=110, name="coffee").to_room_definition(2),
        ],
        replace=True,
    )
    session = memory_session("s")
    await engine.attach_session(session, PlayerRuntime(penguin_id=1, nickname="a"))
    await engine.rooms.join(session, 100)

    engine.hydrate_places(
        [PlaceDefinition(ext_id=110, name="coffee+").to_room_definition(2)],
        replace=True,
    )
    # Occupied town stays even though absent from the new catalog set.
    town = engine.rooms.get_by_ext(100)
    assert town is not None
    assert 1 in town.occupants
    assert engine.rooms.get_by_ext(110).definition.name == "coffee+"


@pytest.mark.asyncio
async def test_list_active_only_filters() -> None:
    repo = MemoryCatalogRepository()
    await CatalogSeedService(repo).seed_pack(_sample_pack())
    active_items = await repo.list_items(active_only=True)
    all_items = await repo.list_items(active_only=False)
    assert [i.id for i in active_items] == [101]
    assert [i.id for i in all_items] == [101, 102]


@pytest.mark.asyncio
async def test_postgres_catalog_repository_no_session_is_noop() -> None:
    from timesio.content import PostgresCatalogRepository
    from timesio.infra.postgres import FakePostgres

    repo = PostgresCatalogRepository(FakePostgres())
    assert await repo.upsert_items([]) == 0
    assert await repo.upsert_places(
        [PlaceDefinition(ext_id=1, name="x", kind=RoomKind.PLACE)]
    ) == 0
    assert await repo.list_places() == []
    assert await repo.list_items() == []
    assert await repo.list_floors() == []
    assert await repo.list_furniture() == []
    assert await repo.list_igloo_types() == []
    assert await repo.list_puffle_types() == []
    assert await repo.list_stamp_categories() == []
    assert await repo.list_stamps() == []
