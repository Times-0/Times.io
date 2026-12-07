"""Pydantic crumb boundary validation."""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from timesio.content import RoomCatalog, RoomCrumb
from timesio.enums import RoomKind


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


def test_room_crumb_rejects_unknown_fields() -> None:
    with pytest.raises(ValidationError):
        RoomCrumb(internal_id=1, ext_id=100, name="town", mystery=True)  # type: ignore[call-arg]


def test_room_crumb_rejects_non_positive_capacity() -> None:
    with pytest.raises(ValidationError):
        RoomCrumb(internal_id=1, ext_id=100, name="town", max_users=0)
