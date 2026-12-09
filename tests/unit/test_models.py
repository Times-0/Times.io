"""SQLAlchemy mapped class smoke tests (no live DB) — 3NF + full schema invariants."""

from __future__ import annotations

from timesio.infra.base import Base
from timesio.infra.models import (
    Ban,
    CoinBalance,
    CoinLedgerEntry,
    EpfAgent,
    EpfComMessage,
    Floor,
    Friendship,
    FurnitureType,
    IglooHome,
    IglooPlacement,
    IglooType,
    IgnoreListEntry,
    InventoryEntry,
    Item,
    Membership,
    ModerationNote,
    NinjaCardOwnership,
    NinjaProgress,
    OwnedFloor,
    OwnedFurniture,
    OwnedIglooType,
    OwnedToy,
    Penguin,
    PenguinMail,
    PenguinProfile,
    PenguinStamp,
    Place,
    PostcardType,
    Puffle,
    PuffleType,
    Stamp,
    StampCategory,
    World,
)

EXPECTED_TABLES = frozenset(
    {
        "penguins",
        "penguin_profiles",
        "memberships",
        "bans",
        "coin_balances",
        "coin_ledger",
        "worlds",
        "items",
        "places",
        "floors",
        "furniture_types",
        "igloo_types",
        "locations",
        "puffle_types",
        "stamp_categories",
        "stamps",
        "inventory",
        "owned_floors",
        "owned_furniture",
        "owned_igloo_types",
        "owned_locations",
        "penguin_stamps",
        "friendships",
        "ignore_list",
        "igloo_homes",
        "igloo_placements",
        "puffles",
        "ninja_progress",
        "ninja_cards",
        "moderation_notes",
        "postcards",
        "penguin_mail",
        "epf_agents",
        "epf_com_messages",
        "owned_toys",
        "owned_puffle_care_items",
    }
)


def test_owned_puffle_care_items_mapped() -> None:
    from timesio.infra.models import OwnedPuffleCareItem

    assert OwnedPuffleCareItem.__tablename__ == "owned_puffle_care_items"
    assert "owned_puffle_care_items" in Base.metadata.tables
    fks = {
        fk.parent.name: fk.column.table.name
        for fk in OwnedPuffleCareItem.__table__.foreign_keys
    }
    assert fks["penguin_id"] == "penguins"


def test_mapped_tables_registered() -> None:
    tables = Base.metadata.tables
    for name in EXPECTED_TABLES:
        assert name in tables, f"missing mapped table {name}"
    assert Penguin.__tablename__ == "penguins"
    assert Place.__tablename__ == "places"
    assert Item.__tablename__ == "items"
    assert InventoryEntry.__tablename__ == "inventory"
    assert World.__tablename__ == "worlds"


def test_penguins_identity_only_no_demoted_columns() -> None:
    cols = set(Penguin.__table__.c.keys())
    assert cols == {"id", "username", "password_hash", "swid", "email", "created_at"}
    for demoted in (
        "nickname",
        "moderator",
        "is_member",
        "coins_balance",
        "language",
        "color",
        "banned_until",
    ):
        assert demoted not in cols


def test_foreign_keys_point_at_penguins() -> None:
    profile_fk = next(iter(PenguinProfile.__table__.foreign_keys))
    assert profile_fk.column.table.name == "penguins"
    balance_fk = next(iter(CoinBalance.__table__.foreign_keys))
    assert balance_fk.column.table.name == "penguins"
    ledger_fk = next(iter(CoinLedgerEntry.__table__.foreign_keys))
    assert ledger_fk.column.table.name == "penguins"
    membership_fk = next(iter(Membership.__table__.foreign_keys))
    assert membership_fk.column.table.name == "penguins"
    ban_penguin_fks = [
        fk for fk in Ban.__table__.foreign_keys if fk.parent.name == "penguin_id"
    ]
    assert len(ban_penguin_fks) == 1
    assert ban_penguin_fks[0].column.table.name == "penguins"


def test_ledger_uses_reason_code_not_reason() -> None:
    assert "reason_code" in CoinLedgerEntry.__table__.c
    assert "reason" not in CoinLedgerEntry.__table__.c


def _fk_targets(table: object) -> dict[str, str]:
    """Map FK parent column name → referenced table name."""
    return {fk.parent.name: fk.column.table.name for fk in table.foreign_keys}  # type: ignore[attr-defined]


def test_catalog_and_ownership_foreign_keys() -> None:
    place_item_fks = [
        fk for fk in Place.__table__.foreign_keys if fk.parent.name == "required_item_id"
    ]
    assert len(place_item_fks) == 1
    assert place_item_fks[0].column.table.name == "items"

    inv_fks = _fk_targets(InventoryEntry.__table__)
    assert inv_fks["penguin_id"] == "penguins"
    assert inv_fks["item_id"] == "items"

    assert _fk_targets(OwnedFloor.__table__) == {
        "penguin_id": "penguins",
        "floor_id": "floors",
    }
    assert _fk_targets(OwnedFurniture.__table__) == {
        "penguin_id": "penguins",
        "furniture_type_id": "furniture_types",
    }
    assert _fk_targets(OwnedIglooType.__table__) == {
        "penguin_id": "penguins",
        "igloo_type_id": "igloo_types",
    }
    from timesio.infra.models import OwnedLocation

    assert _fk_targets(OwnedLocation.__table__) == {
        "penguin_id": "penguins",
        "location_id": "locations",
    }

    stamp_fk = next(iter(Stamp.__table__.foreign_keys))
    assert stamp_fk.column.table.name == "stamp_categories"

    assert _fk_targets(PenguinStamp.__table__) == {
        "penguin_id": "penguins",
        "stamp_id": "stamps",
    }
    assert _fk_targets(Friendship.__table__) == {
        "penguin_id": "penguins",
        "friend_id": "penguins",
    }
    assert _fk_targets(IgnoreListEntry.__table__) == {
        "penguin_id": "penguins",
        "ignore_id": "penguins",
    }

    home_fks = _fk_targets(IglooHome.__table__)
    assert home_fks["penguin_id"] == "penguins"
    assert home_fks["igloo_type_id"] == "igloo_types"
    assert home_fks["floor_id"] == "floors"
    assert home_fks["location_id"] == "locations"

    placement_fks = _fk_targets(IglooPlacement.__table__)
    assert placement_fks["penguin_id"] == "igloo_homes"
    assert placement_fks["furniture_type_id"] == "furniture_types"

    assert _fk_targets(Puffle.__table__) == {
        "penguin_id": "penguins",
        "puffle_type_id": "puffle_types",
    }

    ninja_fk = next(iter(NinjaProgress.__table__.foreign_keys))
    assert ninja_fk.column.table.name == "penguins"
    assert {
        "fire_rank",
        "fire_progress",
        "water_rank",
        "water_progress",
        "snow_rank",
        "snow_progress",
    }.issubset(NinjaProgress.__table__.c.keys())
    assert _fk_targets(NinjaCardOwnership.__table__) == {"penguin_id": "penguins"}
    assert _fk_targets(OwnedToy.__table__) == {"penguin_id": "penguins"}

    assert _fk_targets(ModerationNote.__table__) == {
        "penguin_id": "penguins",
        "author_id": "penguins",
    }

    assert _fk_targets(PenguinMail.__table__) == {
        "recipient_id": "penguins",
        "sender_id": "penguins",
        "postcard_type_id": "postcards",
    }
    assert list(PostcardType.__table__.primary_key.columns.keys()) == ["id"]


def test_catalog_primary_keys_are_client_ids() -> None:
    assert list(Item.__table__.primary_key.columns.keys()) == ["id"]
    assert "is_epf" in Item.__table__.c
    assert EpfAgent.__tablename__ == "epf_agents"
    assert EpfComMessage.__tablename__ == "epf_com_messages"
    assert _fk_targets(EpfAgent.__table__) == {"penguin_id": "penguins"}
    assert list(Place.__table__.primary_key.columns.keys()) == ["ext_id"]
    assert list(Floor.__table__.primary_key.columns.keys()) == ["id"]
    assert list(FurnitureType.__table__.primary_key.columns.keys()) == ["id"]
    assert list(IglooType.__table__.primary_key.columns.keys()) == ["id"]
    assert list(PuffleType.__table__.primary_key.columns.keys()) == ["id"]
    assert list(StampCategory.__table__.primary_key.columns.keys()) == ["id"]
    assert list(Stamp.__table__.primary_key.columns.keys()) == ["id"]
    assert list(PostcardType.__table__.primary_key.columns.keys()) == ["id"]


def test_enum_backed_code_columns_present() -> None:
    assert "kind_code" in Item.__table__.c
    assert "kind_code" in Place.__table__.c
    assert "difficulty_code" in Stamp.__table__.c
    assert "is_recent" in PenguinStamp.__table__.c
    assert "status_code" in Friendship.__table__.c
    assert "privacy_code" in IglooHome.__table__.c
    assert "kind_code" in ModerationNote.__table__.c
    assert "reason_code" in Ban.__table__.c
