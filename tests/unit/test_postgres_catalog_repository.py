"""PostgresCatalogRepository upsert/list with a mocked async session."""

from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from dataclasses import dataclass, field
from typing import Any

import pytest

from timesio.content import (
    FloorDefinition,
    FurnitureTypeDefinition,
    IglooTypeDefinition,
    ItemDefinition,
    PlaceDefinition,
    PostgresCatalogRepository,
    PuffleTypeDefinition,
    StampCategoryDefinition,
    StampDefinition,
)
from timesio.enums import ItemKind, RoomKind, StampDifficulty
from timesio.infra.models.floor import Floor
from timesio.infra.models.furniture import FurnitureType
from timesio.infra.models.igloo import IglooType
from timesio.infra.models.item import Item
from timesio.infra.models.place import Place
from timesio.infra.models.puffle import PuffleType
from timesio.infra.models.stamp import Stamp, StampCategory


@dataclass
class _ScalarResult:
    rows: list[Any]

    def all(self) -> list[Any]:
        return list(self.rows)


@dataclass
class _ExecuteResult:
    rows: list[Any]

    def scalars(self) -> _ScalarResult:
        return _ScalarResult(self.rows)


@dataclass
class _FakeSession:
    rows: list[Any]
    executed: list[Any] = field(default_factory=list)
    commits: int = 0

    async def execute(self, statement: Any) -> _ExecuteResult:
        self.executed.append(statement)
        return _ExecuteResult(self.rows)

    async def commit(self) -> None:
        self.commits += 1


@dataclass
class _CatalogPostgres:
    """Minimal PostgresPort stand-in with a recording session."""

    rows: list[Any] = field(default_factory=list)
    last_session: _FakeSession | None = None

    @asynccontextmanager
    async def session(self) -> AsyncIterator[Any]:
        self.last_session = _FakeSession(rows=self.rows)
        yield self.last_session


@pytest.mark.asyncio
async def test_postgres_catalog_upsert_places_executes_and_commits() -> None:
    pg = _CatalogPostgres()
    repo = PostgresCatalogRepository(pg)
    count = await repo.upsert_places(
        [
            PlaceDefinition(
                ext_id=100,
                name="town",
                kind=RoomKind.PLACE,
                max_users=80,
                member_only=False,
                required_item=None,
                is_active=True,
            )
        ]
    )
    assert count == 1
    assert pg.last_session is not None
    assert len(pg.last_session.executed) == 1
    assert pg.last_session.commits == 1


@pytest.mark.asyncio
async def test_postgres_catalog_list_places_maps_rows() -> None:
    pg = _CatalogPostgres(
        rows=[
            Place(
                ext_id=100,
                name="town",
                kind_code=RoomKind.PLACE.value,
                max_users=80,
                member_only=False,
                required_item_id=None,
                is_active=True,
            ),
            Place(
                ext_id=200,
                name="vip",
                kind_code=RoomKind.PLACE.value,
                max_users=40,
                member_only=True,
                required_item_id=101,
                is_active=False,
            ),
        ]
    )
    repo = PostgresCatalogRepository(pg)
    active = await repo.list_places(active_only=True)
    assert [p.ext_id for p in active] == [100]
    assert active[0].name == "town"

    all_rows = await repo.list_places(active_only=False)
    assert [p.ext_id for p in all_rows] == [100, 200]
    vip = all_rows[1]
    assert vip.member_only is True
    assert vip.required_item == 101
    assert vip.is_active is False


@pytest.mark.asyncio
async def test_postgres_catalog_upsert_and_list_items() -> None:
    pg = _CatalogPostgres()
    repo = PostgresCatalogRepository(pg)
    assert (
        await repo.upsert_items(
            [ItemDefinition(id=7, name="Blue", kind=ItemKind.COLOR, cost=20)]
        )
        == 1
    )
    assert pg.last_session is not None
    assert pg.last_session.commits == 1

    pg.rows = [
        Item(
            id=7,
            name="Blue",
            kind_code=ItemKind.COLOR.value,
            cost=20,
            member_only=False,
            is_active=True,
        )
    ]
    items = await repo.list_items()
    assert len(items) == 1
    assert items[0].kind is ItemKind.COLOR
    assert items[0].cost == 20


@pytest.mark.asyncio
async def test_postgres_catalog_list_remaining_slices() -> None:
    pg = _CatalogPostgres(
        rows=[
            Floor(id=1, name="Wood", cost=0, member_only=False, is_active=True),
        ]
    )
    repo = PostgresCatalogRepository(pg)
    floors = await repo.list_floors()
    assert floors == [
        FloorDefinition(id=1, name="Wood", cost=0, member_only=False, is_active=True)
    ]

    pg.rows = [
        FurnitureType(
            id=2,
            name="Chair",
            cost=50,
            member_only=False,
            max_quantity=10,
            is_active=True,
        )
    ]
    furniture = await repo.list_furniture()
    assert furniture[0] == FurnitureTypeDefinition(
        id=2, name="Chair", cost=50, member_only=False, max_quantity=10, is_active=True
    )

    pg.rows = [IglooType(id=3, name="Basic", cost=0, member_only=False, is_active=True)]
    assert await repo.list_igloo_types() == [
        IglooTypeDefinition(id=3, name="Basic", cost=0, member_only=False, is_active=True)
    ]

    from timesio.content.definitions import LocationDefinition
    from timesio.infra.models.location import Location

    pg.rows = [Location(id=8, name="Beach", cost=75, member_only=False, is_active=True)]
    assert await repo.list_locations() == [
        LocationDefinition(id=8, name="Beach", cost=75, member_only=False, is_active=True)
    ]

    pg.rows = [
        PuffleType(
            id=4,
            name="Blue",
            cost=800,
            member_only=False,
            max_health=100,
            is_active=True,
        )
    ]
    assert await repo.list_puffle_types() == [
        PuffleTypeDefinition(
            id=4, name="Blue", cost=800, member_only=False, max_health=100, is_active=True
        )
    ]

    pg.rows = [StampCategory(id=1, name="Act", sort_order=2)]
    assert await repo.list_stamp_categories() == [
        StampCategoryDefinition(id=1, name="Act", sort_order=2)
    ]

    pg.rows = [
        Stamp(
            id=9,
            category_id=1,
            name="Hi",
            description="",
            difficulty_code=StampDifficulty.EASY.value,
            is_active=True,
        )
    ]
    stamps = await repo.list_stamps()
    assert stamps == [
        StampDefinition(
            id=9,
            category_id=1,
            name="Hi",
            description="",
            difficulty=StampDifficulty.EASY,
            is_active=True,
        )
    ]


@pytest.mark.asyncio
async def test_postgres_catalog_empty_upsert_short_circuits() -> None:
    pg = _CatalogPostgres()
    repo = PostgresCatalogRepository(pg)
    assert await repo.upsert_places([]) == 0
    assert await repo.upsert_items([]) == 0
    assert await repo.upsert_floors([]) == 0
    assert await repo.upsert_furniture([]) == 0
    assert await repo.upsert_igloo_types([]) == 0
    assert await repo.upsert_locations([]) == 0
    assert await repo.upsert_puffle_types([]) == 0
    assert await repo.upsert_stamp_categories([]) == 0
    assert await repo.upsert_stamps([]) == 0
    assert pg.last_session is None
