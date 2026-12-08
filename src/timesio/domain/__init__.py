"""Domain kernel: world + room + chat + match/waddle."""

from timesio.domain.chat import ChatSayResult, ChatSayStatus, ChatService
from timesio.domain.economy import EconomyService, LedgerEntry, MemoryEconomyStore
from timesio.domain.match import (
    Match,
    MatchService,
    MatchSettler,
    Participant,
    StubMatchRules,
    WaddleDefinition,
)
from timesio.domain.room import RoomService
from timesio.domain.world import WorldEngine
from timesio.enums import RoomKind
from timesio.errors import RoomError, WireError

__all__ = [
    "ChatSayResult",
    "ChatSayStatus",
    "ChatService",
    "EconomyService",
    "LedgerEntry",
    "Match",
    "MatchService",
    "MatchSettler",
    "MemoryEconomyStore",
    "Participant",
    "RoomError",
    "RoomKind",
    "RoomService",
    "StubMatchRules",
    "WaddleDefinition",
    "WireError",
    "WorldEngine",
]
