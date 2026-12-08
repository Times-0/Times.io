"""Centralized enumerations for Times.io (StrEnum / IntEnum / phase tags)."""

from __future__ import annotations

from enum import IntEnum, StrEnum


class ClientMode(StrEnum):
    CROSS = "cross"
    AS2 = "as2"
    AS3 = "as3"


class SyncMode(StrEnum):
    EVENTS = "events"
    DB_LISTEN = "db_listen"
    BOTH = "both"


class Capability(StrEnum):
    AS2 = "as2"
    AS3 = "as3"


class ModeratorLevel(IntEnum):
    """Wire moderator field; stealth/mascot are special levels."""

    NONE = 0
    MODERATOR = 1
    STEALTH = 2
    MASCOT = 3


class RoomKind(StrEnum):
    PLACE = "place"
    ARCADE = "arcade"
    MATCH_ARENA = "match_arena"
    IGLOO = "igloo"


class MatchKind(StrEnum):
    WADDLE = "waddle"
    TABLE = "table"
    SOLO_SCORE = "solo_score"


class PacketKind(StrEnum):
    XML = "xml"
    XT = "xt"
    POLICY = "policy"
    UNKNOWN = "unknown"


class ConnectionPhase(StrEnum):
    POLICY = "policy"
    LOGIN = "login"
    WORLD_PRE_JS = "world_pre_js"
    WORLD = "world"


class XtCategory(StrEnum):
    """XT category token (wire ``%xt%<category>%…%``)."""

    JOIN = "j"
    USER = "u"
    MESSAGE = "m"
    INVENTORY = "i"
    TABLE = "a"
    WADDLE = "z"
    IGLOO = "g"
    PUFFLE = "p"
    NINJA = "n"
    JUMP = "q"
    ERROR = "e"


class XtAction(StrEnum):
    """Base marker for category-scoped XT handler tokens."""


class JoinAction(XtAction):
    JOIN_SERVER = "js"
    JOIN_ROOM = "jr"
    JOIN_PLAYER = "jp"
    GET_ROOM_SYNCED = "grs"
    GET_JOINED_IGLOO = "gji"


class UserAction(XtAction):
    HEARTBEAT = "h"
    SEND_POSITION = "sp"
    SEND_FRAME = "sf"
    SEND_ACTION = "sa"
    SEND_EMOTE = "se"
    SEND_SAFE = "ss"
    SEND_SNOWBALL = "sb"


class XmlAction(StrEnum):
    """SmartFox XML ``action`` attribute values used by gateways."""

    POLICY = "policy"
    VER_CHK = "verChk"
    RND_K = "rndK"
    LOGIN = "login"
    API_OK = "apiOK"
    API_KO = "apiKO"


def xt_action_key(category: XtCategory | str, action: XtAction | str) -> str:
    """Build dual-form action key ``j#jr`` from category + handler tokens."""
    cat = category.value if isinstance(category, XtCategory) else category
    act = action.value if isinstance(action, XtAction) else str(action)
    if "#" in act:
        return act
    return f"{cat}#{act}"
