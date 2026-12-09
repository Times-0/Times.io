"""SQLAlchemy mapped table classes (green 3NF schema)."""

from timesio.infra.models.ban import Ban
from timesio.infra.models.economy import CoinBalance, CoinLedgerEntry
from timesio.infra.models.epf import EpfAgent, EpfComMessage
from timesio.infra.models.floor import Floor, OwnedFloor
from timesio.infra.models.friendship import Friendship
from timesio.infra.models.furniture import FurnitureType, OwnedFurniture
from timesio.infra.models.igloo import IglooHome, IglooPlacement, IglooType, OwnedIglooType
from timesio.infra.models.ignore import IgnoreListEntry
from timesio.infra.models.inventory import InventoryEntry
from timesio.infra.models.item import Item
from timesio.infra.models.location import Location, OwnedLocation
from timesio.infra.models.mail import PenguinMail, PostcardType
from timesio.infra.models.membership import Membership
from timesio.infra.models.moderation_note import ModerationNote
from timesio.infra.models.music import MusicTrack, MusicTrackLike
from timesio.infra.models.ninja import NinjaCardOwnership, NinjaProgress
from timesio.infra.models.penguin import Penguin
from timesio.infra.models.place import Place
from timesio.infra.models.profile import PenguinProfile
from timesio.infra.models.puffle import OwnedPuffleCareItem, Puffle, PuffleType
from timesio.infra.models.redeem import (
    PenguinRedemptionBook,
    PenguinRedemptionCode,
    RedemptionCode,
    RedemptionCodeItem,
)
from timesio.infra.models.stamp import (
    PenguinStamp,
    Stamp,
    StampBookCover,
    StampBookCoverItem,
    StampBookCoverStamp,
    StampCategory,
)
from timesio.infra.models.toy import OwnedToy
from timesio.infra.models.world import World

__all__ = [
    "Ban",
    "CoinBalance",
    "CoinLedgerEntry",
    "EpfAgent",
    "EpfComMessage",
    "Floor",
    "Friendship",
    "FurnitureType",
    "IgnoreListEntry",
    "IglooHome",
    "IglooPlacement",
    "IglooType",
    "InventoryEntry",
    "Item",
    "Location",
    "Membership",
    "ModerationNote",
    "MusicTrack",
    "MusicTrackLike",
    "NinjaCardOwnership",
    "NinjaProgress",
    "OwnedFloor",
    "OwnedFurniture",
    "OwnedIglooType",
    "OwnedLocation",
    "OwnedPuffleCareItem",
    "OwnedToy",
    "Penguin",
    "PenguinMail",
    "PenguinProfile",
    "PenguinRedemptionBook",
    "PenguinRedemptionCode",
    "PenguinStamp",
    "Place",
    "PostcardType",
    "Puffle",
    "PuffleType",
    "RedemptionCode",
    "RedemptionCodeItem",
    "Stamp",
    "StampBookCover",
    "StampBookCoverItem",
    "StampBookCoverStamp",
    "StampCategory",
    "World",
]
