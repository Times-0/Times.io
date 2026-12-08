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
from timesio.domain.friends import (
    FriendJumpTarget,
    FriendPresence,
    FriendService,
    FriendshipEdge,
    MemoryFriendStore,
    PostgresFriendStore,
)
from timesio.domain.furniture import (
    BuyFurnitureResult,
    FurnitureError,
    FurniturePlacement,
    FurnitureService,
    IglooHomeState,
    MemoryFurnitureStore,
    OwnedFurnitureQty,
    PostgresFurnitureStore,
)
from timesio.domain.igloo import IglooService, JumpInfoWorld
from timesio.domain.inventory import (
    BuyItemResult,
    EquipResult,
    InventoryError,
    InventoryService,
    MemoryInventoryStore,
    OutfitState,
    PostgresInventoryStore,
)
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
    "BuyFurnitureResult",
    "BuyItemResult",
    "EconomyService",
    "EquipResult",
    "FriendJumpTarget",
    "FriendPresence",
    "FriendService",
    "FriendshipEdge",
    "FurnitureError",
    "FurniturePlacement",
    "FurnitureService",
    "IglooHomeState",
    "IglooService",
    "InventoryError",
    "InventoryService",
    "JumpInfoWorld",
    "LedgerEntry",
    "Match",
    "MatchService",
    "MatchSettler",
    "ADOPT_COST",
    "CareOutcome",
    "MemoryEconomyStore",
    "MemoryFriendStore",
    "MemoryFurnitureStore",
    "MemoryInventoryStore",
    "MemoryPuffleStore",
    "ModerationToolResult",
    "ModerationToolsService",
    "OutfitState",
    "OwnedFurnitureQty",
    "OwnedPuffle",
    "Participant",
    "PostgresEconomyStore",
    "PostgresFriendStore",
    "PostgresFurnitureStore",
    "PostgresInventoryStore",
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
