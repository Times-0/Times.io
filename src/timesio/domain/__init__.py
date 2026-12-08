"""Domain kernel: world + room + chat + match/waddle + economy."""

from timesio.domain.chat import ChatSayResult, ChatSayStatus, ChatService
from timesio.domain.commands import (
    ChatCommandContext,
    ChatCommandRegistry,
    ChatCommandResult,
    build_default_commands,
)
from timesio.domain.economy import (
    EconomyService,
    LedgerEntry,
    MemoryEconomyStore,
    PostgresEconomyStore,
)
from timesio.domain.igloo import IglooService, JumpInfoWorld
from timesio.domain.match import (
    Match,
    MatchService,
    MatchSettler,
    Participant,
    StubMatchRules,
    WaddleDefinition,
)
from timesio.domain.moderation_tools import ModerationToolResult, ModerationToolsService
from timesio.domain.puffle import (
    MemoryPuffleStore,
    OwnedPuffle,
    PostgresPuffleStore,
    PuffleCareMeters,
    PuffleService,
)
from timesio.domain.room import RoomService
from timesio.domain.world import WorldEngine
from timesio.enums import RoomKind
from timesio.errors import RoomError, WireError

__all__ = [
    "ChatCommandContext",
    "ChatCommandRegistry",
    "ChatCommandResult",
    "ChatSayResult",
    "ChatSayStatus",
    "ChatService",
    "EconomyService",
    "IglooService",
    "JumpInfoWorld",
    "LedgerEntry",
    "Match",
    "MatchService",
    "MatchSettler",
    "MemoryEconomyStore",
    "MemoryPuffleStore",
    "ModerationToolResult",
    "ModerationToolsService",
    "OwnedPuffle",
    "Participant",
    "PostgresEconomyStore",
    "PostgresPuffleStore",
    "PuffleCareMeters",
    "PuffleService",
    "RoomError",
    "RoomKind",
    "RoomService",
    "StubMatchRules",
    "WaddleDefinition",
    "WireError",
    "WorldEngine",
    "build_default_commands",
]
