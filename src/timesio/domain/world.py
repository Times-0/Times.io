"""World engine: capacity, join-server spine, presence, routes into RoomService."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, field

from timesio.domain.card_jitsu import (
    CARD_JITSU_ARENA_EXT_ID,
    DOJO_COURT_EXT_ID,
    SENSEI_ROOM_EXT_ID,
    CardJitsuMatService,
)
from timesio.domain.card_jitsu_snow import (
    CARD_JITSU_SNOW_GAME_EXT_ID,
    SNOW_DOJO_EXT_ID,
    CardJitsuSnowService,
)
from timesio.domain.chat import ChatService
from timesio.domain.dance_club import DanceClubBroadcastService
from timesio.domain.economy import EconomyService, MemoryEconomyStore
from timesio.domain.epf import EpfService
from timesio.domain.event_bus import EventBusPort, MemoryEventBus
from timesio.domain.extensions import ModuleRegistry, build_default_module_registry
from timesio.domain.friends import FriendService
from timesio.domain.friends_presence_bridge import FriendsPresenceBridge
from timesio.domain.furniture import FurnitureService
from timesio.domain.game_session import GameSessionService
from timesio.domain.igloo import IglooService
from timesio.domain.igloo_inventory import IglooInventoryService
from timesio.domain.ignore import IgnoreService
from timesio.domain.inventory import InventoryService
from timesio.domain.mail import MailService
from timesio.domain.match import MatchService, MatchSettler
from timesio.domain.match_rules.card_jitsu_fire import (
    CARD_JITSU_FIRE_ARENA_EXT_ID,
    DOJO_FIRE_EXT_ID,
    FIRE_SENSEI_ROOM_EXT_ID,
)
from timesio.domain.match_rules.card_jitsu_water import (
    CARD_JITSU_WATER_ARENA_EXT_ID,
    DOJO_WATER_EXT_ID,
    WATER_SENSEI_ROOM_EXT_ID,
)
from timesio.domain.match_rules.sled import SKI_HILL_EXT_ID, SLED_ARENA_EXT_ID
from timesio.domain.match_rules.treasure_hunt import COVE_EXT_ID
from timesio.domain.matchmaking import MatchmakingBridge
from timesio.domain.moderation_tools import ModerationToolsService
from timesio.domain.music import (
    SOUND_STUDIO_DECK_EXT_ID,
    SOUND_STUDIO_ROOM_EXT_ID,
    MusicTrackService,
)
from timesio.domain.ninja import NinjaService
from timesio.domain.object_store import MemoryObjectStore, ObjectStorePort
from timesio.domain.party import PartyService
from timesio.domain.player import PlayerRuntime
from timesio.domain.plugin_config import PluginConfig
from timesio.domain.presence import PresenceService
from timesio.domain.puffle import PuffleService
from timesio.domain.redeem import RedeemService
from timesio.domain.registry import WorldRegistry
from timesio.domain.room import JoinResult, RoomDefinition, RoomService
from timesio.domain.session import Session
from timesio.domain.stamp import StampService
from timesio.domain.stamp_cover import StampCoverService
from timesio.domain.table import TableService
from timesio.domain.toy import ToyService
from timesio.domain.transform import TransformService
from timesio.enums import RoomKind, SyncChannel
from timesio.errors import WireError
from timesio.moderation import BanRecord, ChatModerationService
from timesio.protocol.adapters.stamp import stamp_id_tuple
from timesio.protocol.packets import (
    GetPlayerStampsPacket,
    JoinServerPacket,
    LoadPlayerPacket,
    WireEncodable,
)
from timesio.sync import SyncDispatcher


@dataclass
class WorldEngine:
    """Orchestrates post-auth world join and owns the room service."""

    world_id: str
    capacity: int
    rooms: RoomService = field(default_factory=RoomService)
    default_room_ext_id: int = 100
    sessions: dict[str, Session] = field(default_factory=dict)
    players: dict[int, Session] = field(default_factory=dict)
    presence: PresenceService | None = None
    registry: WorldRegistry | None = None
    place_definitions: Sequence[RoomDefinition] | None = None
    seed_builtin_places: bool = True
    chat: ChatService | None = None
    chat_moderation: ChatModerationService | None = None
    matches: MatchService | None = None
    matchmaking: MatchmakingBridge | None = None
    event_bus: EventBusPort | None = None
    extensions: ModuleRegistry | None = None
    plugin_config: PluginConfig | None = None
    seed_builtin_waddles: bool = True
    tables: TableService | None = None
    seed_builtin_tables: bool = True
    games: GameSessionService | None = None
    seed_builtin_games: bool = True
    economy: EconomyService | None = None
    mod_tools: ModerationToolsService | None = None
    igloos: IglooService | None = None
    puffles: PuffleService | None = None
    furniture: FurnitureService | None = None
    igloo_inventory: IglooInventoryService | None = None
    inventory: InventoryService | None = None
    mail: MailService | None = None
    friends: FriendService | None = None
    friends_presence: FriendsPresenceBridge | None = None
    ignore: IgnoreService | None = None
    stamps: StampService | None = None
    stamp_covers: StampCoverService | None = None
    epf: EpfService | None = None
    toys: ToyService | None = None
    ninja: NinjaService | None = None
    card_jitsu: CardJitsuMatService | None = None
    card_jitsu_snow: CardJitsuSnowService | None = None
    music: MusicTrackService | None = None
    object_store: ObjectStorePort | None = None
    dance_club: DanceClubBroadcastService | None = None
    redeem: RedeemService | None = None
    party: PartyService | None = None
    transform: TransformService | None = None
    sync: SyncDispatcher | None = None

    def __post_init__(self) -> None:
        if self.place_definitions is not None:
            for definition in self.place_definitions:
                self.rooms.register(definition)
        elif self.seed_builtin_places and not self.rooms.get_by_ext(self.default_room_ext_id):
            self.seed_default_places()

        if self.economy is None:
            self.economy = EconomyService(store=MemoryEconomyStore(), sync=self.sync)
        else:
            if self.sync is not None and self.economy.sync is None:
                self.economy.sync = self.sync
        self.economy.bind_sessions(lambda penguin_id: self.players.get(penguin_id))

        if self.chat is None:
            moderation = self.chat_moderation or ChatModerationService()
            self.chat = ChatService(
                rooms=self.rooms,
                moderation=moderation,
                economy=self.economy,
            )
        else:
            self.chat.bind_rooms(self.rooms)
            self.chat.bind_economy(self.economy)

        if self.matches is None:
            self.matches = MatchService(
                rooms=self.rooms,
                economy=self.economy,
            )
        else:
            self.matches.bind_rooms(self.rooms)
            self.matches.economy = self.economy
            self.matches.settler = MatchSettler(economy=self.economy)
        # Builtin waddles seed after ``extensions`` wires ``rules_lookup``.

        if self.event_bus is None:
            self.event_bus = MemoryEventBus()

        if self.matchmaking is None:
            self.matchmaking = MatchmakingBridge(
                matches=self.matches,
                world_id=self.world_id,
            )
        else:
            self.matchmaking.bind_matches(self.matches)
            self.matchmaking.bind_world(self.world_id)

        if self.tables is None:
            self.tables = TableService(rooms=self.rooms, economy=self.economy)
        else:
            self.tables.bind_rooms(self.rooms)
            self.tables.bind_economy(self.economy)
        # Builtin tables seed after ``extensions`` wires ``rules_lookup``.

        if self.games is None:
            self.games = GameSessionService(
                rooms=self.rooms,
                economy=self.economy,
                seed_builtin=self.seed_builtin_games,
            )
        else:
            self.games.bind_rooms(self.rooms)
            self.games.bind_economy(self.economy)
            if self.seed_builtin_games:
                self.games.seed_default_games()

        if self.mod_tools is None:
            self.mod_tools = ModerationToolsService(
                find_session=lambda penguin_id: self.players.get(penguin_id),
                disconnect=self.disconnect,
                sessions=self.players,
            )
        else:
            self.mod_tools.bind(
                find_session=lambda penguin_id: self.players.get(penguin_id),
                disconnect=self.disconnect,
                sessions=self.players,
            )

        if self.extensions is None:
            assert self.chat is not None
            self.extensions = build_default_module_registry(
                rooms=self.rooms,
                economy=self.economy,
                commands=self.chat.commands,
                mod_tools=self.mod_tools,
                plugin_config=self.plugin_config,
            )
        else:
            if self.extensions.commands is None and self.chat is not None:
                self.extensions.commands = self.chat.commands
            if self.extensions.mod_tools is None:
                self.extensions.mod_tools = self.mod_tools
            if not self.extensions.frozen:
                self.extensions.freeze()
        assert self.matches is not None
        assert self.tables is not None
        rules_lookup = self.extensions.as_rules_lookup()
        self.matches.bind_rules_lookup(rules_lookup)
        self.tables.bind_rules_lookup(rules_lookup)
        if self.seed_builtin_waddles:
            self.matches.seed_default_waddles()
            self.matches.seed_ski_hill_tracks()
        if self.card_jitsu is None:
            self.card_jitsu = CardJitsuMatService(matches=self.matches, rooms=self.rooms)
        else:
            self.card_jitsu.matches = self.matches
            self.card_jitsu.rooms = self.rooms
        if self.seed_builtin_waddles:
            self.card_jitsu.seed_dojo_mats()
            self.card_jitsu.seed_fire_mats()
            self.card_jitsu.seed_water_mats()
        if self.card_jitsu_snow is None:
            self.card_jitsu_snow = CardJitsuSnowService()
        if self.seed_builtin_tables:
            self.tables.seed_default_tables()

        if self.igloos is None:
            self.igloos = IglooService(rooms=self.rooms, world_id=self.world_id)
        else:
            self.igloos.bind_rooms(self.rooms)
            self.igloos.world_id = self.world_id

        if self.puffles is None:
            self.puffles = PuffleService(rooms=self.rooms)
        else:
            self.puffles.bind_rooms(self.rooms)

        if self.furniture is None:
            self.furniture = FurnitureService()

        if self.igloo_inventory is None:
            self.igloo_inventory = IglooInventoryService()

        if self.inventory is None:
            self.inventory = InventoryService()

        if self.mail is None:
            self.mail = MailService()

        if self.friends is None:
            self.friends = FriendService(
                presence=self.presence,
                registry=self.registry,
            )
        else:
            if self.friends.presence is None and self.presence is not None:
                self.friends.presence = self.presence
            if self.friends.registry is None and self.registry is not None:
                self.friends.registry = self.registry

        if self.friends_presence is None:
            self.friends_presence = FriendsPresenceBridge(friends=self.friends)
        else:
            self.friends_presence.bind_friends(self.friends)

        if self.ignore is None:
            self.ignore = IgnoreService()

        if self.stamps is None:
            self.stamps = StampService()
        if self.games is not None:
            self.games.bind_stamps(self.stamps)

        if self.stamp_covers is None:
            self.stamp_covers = StampCoverService(
                stamps=self.stamps,
                inventory=self.inventory,
            )
        else:
            if self.stamp_covers.stamps is None:
                self.stamp_covers.bind_stamps(self.stamps)
            if self.stamp_covers.inventory is None:
                self.stamp_covers.bind_inventory(self.inventory)

        if self.epf is None:
            self.epf = EpfService(inventory=self.inventory)
        else:
            if self.epf.inventory is None:
                self.epf.bind_inventory(self.inventory)

        if self.toys is None:
            self.toys = ToyService()

        if self.ninja is None:
            self.ninja = NinjaService()

        if self.object_store is None:
            self.object_store = MemoryObjectStore()

        if self.music is None:
            self.music = MusicTrackService(blobs=self.object_store)
        elif self.music.blobs is None:
            self.music.blobs = self.object_store

        if self.dance_club is None:
            self.dance_club = DanceClubBroadcastService(
                music=self.music,
                rooms=self.rooms,
                studio_ext_id=SOUND_STUDIO_ROOM_EXT_ID,
            )
        else:
            self.dance_club.music = self.music
            self.dance_club.rooms = self.rooms

        if self.redeem is None:
            self.redeem = RedeemService(
                inventory=self.inventory,
                economy=self.economy,
            )
        else:
            if self.redeem.inventory is None:
                self.redeem.bind_inventory(self.inventory)
            if self.redeem.economy is None:
                self.redeem.bind_economy(self.economy)

        if self.party is None:
            self.party = PartyService(economy=self.economy)
        else:
            if self.party.economy is None:
                self.party.bind_economy(self.economy)

        if self.transform is None:
            self.transform = TransformService()

        if self.sync is not None:
            self.sync.subscribe(self._on_sync_invalidate)

    def seed_default_places(self) -> None:
        """Minimal place set so tests and early gateways have a town."""
        self.rooms.register(
            RoomDefinition(
                internal_id=1,
                ext_id=100,
                name="town",
                kind=RoomKind.PLACE,
                max_users=80,
            )
        )
        self.rooms.register(
            RoomDefinition(
                internal_id=2,
                ext_id=110,
                name="coffee",
                kind=RoomKind.PLACE,
                max_users=80,
            )
        )
        self.rooms.register(
            RoomDefinition(
                internal_id=111,
                ext_id=111,
                name="book",
                kind=RoomKind.PLACE,
                max_users=80,
            )
        )
        self.rooms.register(
            RoomDefinition(
                internal_id=3,
                ext_id=200,
                name="member_lounge",
                kind=RoomKind.PLACE,
                max_users=40,
                member_only=True,
            )
        )
        self.rooms.register(
            RoomDefinition(
                internal_id=900,
                ext_id=900,
                name="match_stub",
                kind=RoomKind.MATCH_ARENA,
                max_users=4,
            )
        )
        self.rooms.register(
            RoomDefinition(
                internal_id=SOUND_STUDIO_ROOM_EXT_ID,
                ext_id=SOUND_STUDIO_ROOM_EXT_ID,
                name="sound_studio",
                kind=RoomKind.PLACE,
                max_users=80,
            )
        )
        self.rooms.register(
            RoomDefinition(
                internal_id=SOUND_STUDIO_DECK_EXT_ID,
                ext_id=SOUND_STUDIO_DECK_EXT_ID,
                name="sound_studio_deck",
                kind=RoomKind.PLACE,
                max_users=40,
            )
        )
        self.rooms.register(
            RoomDefinition(
                internal_id=DOJO_COURT_EXT_ID,
                ext_id=DOJO_COURT_EXT_ID,
                name="dojo_court",
                kind=RoomKind.PLACE,
                max_users=80,
            )
        )
        self.rooms.register(
            RoomDefinition(
                internal_id=SENSEI_ROOM_EXT_ID,
                ext_id=SENSEI_ROOM_EXT_ID,
                name="sensei_room",
                kind=RoomKind.PLACE,
                max_users=40,
            )
        )
        self.rooms.register(
            RoomDefinition(
                internal_id=CARD_JITSU_ARENA_EXT_ID,
                ext_id=CARD_JITSU_ARENA_EXT_ID,
                name="card_jitsu_arena",
                kind=RoomKind.MATCH_ARENA,
                max_users=4,
            )
        )
        self.rooms.register(
            RoomDefinition(
                internal_id=FIRE_SENSEI_ROOM_EXT_ID,
                ext_id=FIRE_SENSEI_ROOM_EXT_ID,
                name="fire_sensei_room",
                kind=RoomKind.PLACE,
                max_users=40,
            )
        )
        self.rooms.register(
            RoomDefinition(
                internal_id=DOJO_FIRE_EXT_ID,
                ext_id=DOJO_FIRE_EXT_ID,
                name="dojo_fire",
                kind=RoomKind.PLACE,
                max_users=80,
            )
        )
        self.rooms.register(
            RoomDefinition(
                internal_id=CARD_JITSU_FIRE_ARENA_EXT_ID,
                ext_id=CARD_JITSU_FIRE_ARENA_EXT_ID,
                name="card_jitsu_fire_arena",
                kind=RoomKind.MATCH_ARENA,
                max_users=4,
            )
        )
        self.rooms.register(
            RoomDefinition(
                internal_id=WATER_SENSEI_ROOM_EXT_ID,
                ext_id=WATER_SENSEI_ROOM_EXT_ID,
                name="water_sensei_room",
                kind=RoomKind.PLACE,
                max_users=40,
            )
        )
        self.rooms.register(
            RoomDefinition(
                internal_id=DOJO_WATER_EXT_ID,
                ext_id=DOJO_WATER_EXT_ID,
                name="dojo_water",
                kind=RoomKind.PLACE,
                max_users=80,
            )
        )
        self.rooms.register(
            RoomDefinition(
                internal_id=CARD_JITSU_WATER_ARENA_EXT_ID,
                ext_id=CARD_JITSU_WATER_ARENA_EXT_ID,
                name="card_jitsu_water_arena",
                kind=RoomKind.MATCH_ARENA,
                max_users=4,
            )
        )
        self.rooms.register(
            RoomDefinition(
                internal_id=SNOW_DOJO_EXT_ID,
                ext_id=SNOW_DOJO_EXT_ID,
                name="snow_dojo",
                kind=RoomKind.PLACE,
                max_users=80,
            )
        )
        # Snow game room is client-joinable (``j#jr`` → ``mpsk``); not a waddle arena.
        self.rooms.register(
            RoomDefinition(
                internal_id=CARD_JITSU_SNOW_GAME_EXT_ID,
                ext_id=CARD_JITSU_SNOW_GAME_EXT_ID,
                name="card_jitsu_snow",
                kind=RoomKind.PLACE,
                max_users=40,
            )
        )
        self.rooms.register(
            RoomDefinition(
                internal_id=SKI_HILL_EXT_ID,
                ext_id=SKI_HILL_EXT_ID,
                name="ski_hill",
                kind=RoomKind.PLACE,
                max_users=80,
            )
        )
        self.rooms.register(
            RoomDefinition(
                internal_id=SLED_ARENA_EXT_ID,
                ext_id=SLED_ARENA_EXT_ID,
                name="sled_racing",
                kind=RoomKind.MATCH_ARENA,
                max_users=4,
            )
        )
        self.rooms.register(
            RoomDefinition(
                internal_id=COVE_EXT_ID,
                ext_id=COVE_EXT_ID,
                name="cove",
                kind=RoomKind.PLACE,
                max_users=80,
            )
        )

    def hydrate_places(
        self,
        definitions: Sequence[RoomDefinition],
        *,
        replace: bool = True,
    ) -> None:
        """Register SoR-hydrated place rooms (catalog ``ext_id`` → live rooms).

        Empty world + ``replace``: swap ``RoomService`` and register fresh
        (rebinds chat / match services onto the new room map).
        Players attached: merge definitions in place (update/add; drop empty
        missing places only) so occupants are never kicked by catalog invalidate.
        Occupancy never comes from Postgres — only definitions do.
        """
        if not definitions:
            return
        if replace and not self.players:
            self.rooms = RoomService()
            if self.chat is not None:
                self.chat.bind_rooms(self.rooms)
            if self.matches is not None:
                self.matches.bind_rooms(self.rooms)
            if self.card_jitsu is not None:
                self.card_jitsu.rooms = self.rooms
                if self.matches is not None:
                    self.card_jitsu.matches = self.matches
            if self.tables is not None:
                self.tables.bind_rooms(self.rooms)
            if self.games is not None:
                self.games.bind_rooms(self.rooms)
                if self.seed_builtin_games:
                    self.games.seed_default_games()
            if self.igloos is not None:
                self.igloos.bind_rooms(self.rooms)
            if self.puffles is not None:
                self.puffles.bind_rooms(self.rooms)
            if self.dance_club is not None:
                self.dance_club.rooms = self.rooms
            for definition in definitions:
                self.rooms.register(definition)
            return
        self.rooms.merge_definitions(definitions, drop_missing=replace)
        if self.tables is not None:
            self.tables.bind_rooms(self.rooms)
        if self.games is not None:
            self.games.bind_rooms(self.rooms)
        if self.igloos is not None:
            self.igloos.bind_rooms(self.rooms)
        if self.puffles is not None:
            self.puffles.bind_rooms(self.rooms)
        if self.dance_club is not None:
            self.dance_club.rooms = self.rooms
        if self.card_jitsu is not None:
            self.card_jitsu.rooms = self.rooms

    @property
    def population(self) -> int:
        return len(self.players)

    def is_full(self) -> bool:
        return self.population >= self.capacity

    async def _on_sync_invalidate(self, channel: str, payload: str) -> None:
        """Push ``gtc`` (and later clothing) when SoR invalidates an online player."""
        if channel not in {
            SyncChannel.COINS_CHANGED.value,
            SyncChannel.PLAYER_INVALIDATE.value,
        }:
            return
        if self.economy is None or not payload.strip():
            return
        try:
            penguin_id = int(payload.strip())
        except ValueError:
            return
        await self.economy.push_balance(penguin_id)

    async def attach_session(
        self,
        session: Session,
        player: PlayerRuntime,
        *,
        active_ban: BanRecord | None = None,
    ) -> WireEncodable | None:
        """Bind player to session; reject ban / capacity / already-online."""
        if active_ban is not None and active_ban.is_active():
            return active_ban.to_active_error().wire.as_packet()
        if self.is_full() and player.penguin_id not in self.players:
            return WireError.WORLD_FULL.as_packet()
        if player.penguin_id in self.players:
            return WireError.ALREADY_ONLINE.as_packet()
        if self.presence is not None and not await self.presence.join_world(player.penguin_id):
            return WireError.ALREADY_ONLINE.as_packet()
        session.player = player
        self.sessions[session.session_id] = session
        self.players[player.penguin_id] = session
        if self.puffles is not None:
            await self.puffles.hydrate_player(player)
        if self.epf is not None:
            player.is_agent = await self.epf.is_agent(player.penguin_id)
        if self.registry is not None:
            await self.registry.refresh_population(self.world_id)
        return None

    async def join_server(self, session: Session) -> list[str]:
        """``j#js`` success spine: js / gps / lp stubs then default room join."""
        player = session.player
        if player is None:
            raise RuntimeError("join_server requires a bound player")

        stamp_ids: tuple[int, ...] = ()
        if self.stamps is not None:
            stamp_ids = stamp_id_tuple(await self.stamps.list_stamp_ids(player.penguin_id))

        messages: list[WireEncodable] = [
            JoinServerPacket(
                penguin_id=player.penguin_id,
                agent=int(player.is_agent),
                moderator=player.moderator,
            ),
            GetPlayerStampsPacket(
                penguin_id=player.penguin_id,
                stamp_ids=stamp_ids,
            ),
            LoadPlayerPacket(
                player_string=player.player_string(),
                penguin_id=player.penguin_id,
            ),
        ]
        packets = [m.encode() for m in messages]
        for message in messages:
            await session.write(message)

        result = await self.rooms.join(session, self.default_room_ext_id, x=0, y=0)
        if isinstance(result, JoinResult):
            packets.extend(result.packets_to_joiner)
            if self.presence is not None:
                await self.presence.set_place(player.penguin_id, str(self.default_room_ext_id))
        session.enable_xt()
        return packets

    async def disconnect(self, session: Session) -> None:
        penguin_id = session.player.penguin_id if session.player is not None else None
        if self.matches is not None:
            await self.matches.disconnect(session)
        if self.tables is not None:
            await self.tables.disconnect(session)
        await self.rooms.disconnect(session)
        self.sessions.pop(session.session_id, None)
        if penguin_id is not None:
            self.players.pop(penguin_id, None)
            if self.presence is not None:
                await self.presence.leave_world(penguin_id)
            if self.registry is not None:
                await self.registry.refresh_population(self.world_id)
        session.closed = True

    async def reconcile_presence(self) -> int | None:
        """Reconcile Redis population with local players; ``None`` if no presence."""
        if self.presence is None:
            return None
        pop = await self.presence.reconcile_population(set(self.players))
        if self.registry is not None:
            await self.registry.heartbeat(self.world_id, population=pop)
        return pop
