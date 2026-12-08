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
    ADOPT_COST,
    CareOutcome,
    MemoryPuffleStore,
    OwnedPuffle,
    PostgresPuffleStore,
    PuffleCareMeters,
    PuffleService,
    apply_care,
)
from timesio.domain.registry import RedisWorldRegistry, WorldInstance, WorldRegistry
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
    "ADOPT_COST",
    "CareOutcome",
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
    "RedisWorldRegistry",
    "RoomService",
    "StubMatchRules",
    "WaddleDefinition",
    "WireError",
    "WorldEngine",
    "WorldInstance",
    "WorldRegistry",
    "apply_care",
    "build_default_commands",
]
