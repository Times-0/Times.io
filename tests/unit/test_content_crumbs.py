"""Pydantic crumb boundary validation."""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from timesio.content import ItemCrumb, RoomCatalog, RoomCrumb, StampCatalog, StampCrumb
from timesio.enums import ItemKind, RoomKind


def test_room_catalog_to_definitions() -> None:
    catalog = RoomCatalog(
        rooms=(
            RoomCrumb(internal_id=1, ext_id=100, name="town"),
            RoomCrumb(
                internal_id=2,
                ext_id=200,
                name="vip",
                member_only=True,
                kind=RoomKind.PLACE,
                max_users=40,
            ),
        )
    )
    defs = catalog.definitions()
    assert len(defs) == 2
    assert defs[0].ext_id == 100
    assert defs[1].member_only is True
    assert defs[1].max_users == 40
    assert catalog.internal_id_map() == {100: 1, 200: 2}


def test_room_crumb_rejects_unknown_fields() -> None:
    with pytest.raises(ValidationError):
        RoomCrumb(internal_id=1, ext_id=100, name="town", mystery=True)  # type: ignore[call-arg]


def test_room_crumb_rejects_non_positive_capacity() -> None:
    with pytest.raises(ValidationError):
        RoomCrumb(internal_id=1, ext_id=100, name="town", max_users=0)


def test_item_crumb_rejects_negative_cost() -> None:
    with pytest.raises(ValidationError):
        ItemCrumb(id=1, name="x", kind=ItemKind.COLOR, cost=-1)


def test_stamp_catalog_requires_known_category() -> None:
    with pytest.raises(ValidationError):
        StampCatalog(categories=(), stamps=(StampCrumb(id=1, category_id=2, name="x"),))
