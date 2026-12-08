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
