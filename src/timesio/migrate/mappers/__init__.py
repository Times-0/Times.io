"""Entity mappers for Timeline → Times.io."""

from __future__ import annotations

from timesio.migrate.mappers.assets import AssetsMapper, TargetOwnedAsset
from timesio.migrate.mappers.avatars import AvatarsMapper, TargetAvatarProfile
from timesio.migrate.mappers.bans import BansMapper, TargetBan
from timesio.migrate.mappers.coins import CoinsMapper, TargetCoinLedgerRow, map_coin_reason
from timesio.migrate.mappers.friendship_requests import (
    FriendshipRequestsMapper,
    TargetPendingFriendship,
)
from timesio.migrate.mappers.friendships import FriendshipsMapper, TargetFriendship
from timesio.migrate.mappers.igloo_homes import IglooHomesMapper, TargetIglooHome
from timesio.migrate.mappers.igloo_placements import (
    IglooPlacementsMapper,
    TargetIglooPlacement,
)
from timesio.migrate.mappers.ignores import IgnoresMapper, TargetIgnore
from timesio.migrate.mappers.inventory import InventoryMapper, TargetInventoryEntry
from timesio.migrate.mappers.penguins import PenguinMapper, TargetPenguinAccount

__all__ = [
    "AssetsMapper",
    "AvatarsMapper",
    "BansMapper",
    "CoinsMapper",
    "FriendshipRequestsMapper",
    "FriendshipsMapper",
    "IglooHomesMapper",
    "IglooPlacementsMapper",
    "IgnoresMapper",
    "InventoryMapper",
    "PenguinMapper",
    "TargetAvatarProfile",
    "TargetBan",
    "TargetCoinLedgerRow",
    "TargetFriendship",
    "TargetIglooHome",
    "TargetIglooPlacement",
    "TargetIgnore",
    "TargetInventoryEntry",
    "TargetOwnedAsset",
    "TargetPendingFriendship",
    "TargetPenguinAccount",
    "map_coin_reason",
]
