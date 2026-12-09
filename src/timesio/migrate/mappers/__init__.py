"""Entity mappers for Timeline → Times.io."""

from __future__ import annotations

from timesio.migrate.mappers.assets import AssetsMapper, TargetOwnedAsset
from timesio.migrate.mappers.friendships import FriendshipsMapper, TargetFriendship
from timesio.migrate.mappers.igloo_homes import IglooHomesMapper, TargetIglooHome
from timesio.migrate.mappers.igloo_placements import (
    IglooPlacementsMapper,
    TargetIglooPlacement,
)
from timesio.migrate.mappers.inventory import InventoryMapper, TargetInventoryEntry
from timesio.migrate.mappers.penguins import PenguinMapper, TargetPenguinAccount

__all__ = [
    "AssetsMapper",
    "FriendshipsMapper",
    "IglooHomesMapper",
    "IglooPlacementsMapper",
    "InventoryMapper",
    "PenguinMapper",
    "TargetFriendship",
    "TargetIglooHome",
    "TargetIglooPlacement",
    "TargetInventoryEntry",
    "TargetOwnedAsset",
    "TargetPenguinAccount",
]
