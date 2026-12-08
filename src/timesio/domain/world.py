"""World engine: capacity, join-server spine, presence, routes into RoomService."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, field

from timesio.domain.chat import ChatService
from timesio.domain.match import MatchService
from timesio.domain.player import PlayerRuntime
from timesio.domain.presence import PresenceService
from timesio.domain.room import JoinResult, RoomDefinition, RoomService
from timesio.domain.session import Session
from timesio.enums import RoomKind
from timesio.errors import WireError
from timesio.moderation import BanRecord, ChatModerationService
from timesio.protocol.packets import (
    GetPlayerStampsPacket,
    JoinServerPacket,
    LoadPlayerPacket,
    WireEncodable,
)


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
    place_definitions: Sequence[RoomDefinition] | None = None
    seed_builtin_places: bool = True
    chat: ChatService | None = None
    chat_moderation: ChatModerationService | None = None
    matches: MatchService | None = None
    seed_builtin_waddles: bool = True

    def __post_init__(self) -> None:
        if self.place_definitions is not None:
            for definition in self.place_definitions:
                self.rooms.register(definition)
        elif self.seed_builtin_places and not self.rooms.get_by_ext(self.default_room_ext_id):
            self.seed_default_places()
        if self.chat is None:
            moderation = self.chat_moderation or ChatModerationService()
            self.chat = ChatService(rooms=self.rooms, moderation=moderation)
        else:
            self.chat.bind_rooms(self.rooms)
        if self.matches is None:
            self.matches = MatchService(rooms=self.rooms)
        else:
            self.matches.bind_rooms(self.rooms)
        if self.seed_builtin_waddles:
            self.matches.seed_default_waddles()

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
            for definition in definitions:
                self.rooms.register(definition)
            return
        self.rooms.merge_definitions(definitions, drop_missing=replace)

    @property
    def population(self) -> int:
        return len(self.players)

    def is_full(self) -> bool:
        return self.population >= self.capacity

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
        return None

    async def join_server(self, session: Session) -> list[str]:
        """``j#js`` success spine: js / gps / lp stubs then default room join."""
        player = session.player
        if player is None:
            raise RuntimeError("join_server requires a bound player")

        messages: list[WireEncodable] = [
            JoinServerPacket(
                penguin_id=player.penguin_id,
                moderator=player.moderator,
            ),
            GetPlayerStampsPacket(),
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
        await self.rooms.disconnect(session)
        self.sessions.pop(session.session_id, None)
        if penguin_id is not None:
            self.players.pop(penguin_id, None)
            if self.presence is not None:
                await self.presence.leave_world(penguin_id)
        session.closed = True

    async def reconcile_presence(self) -> int | None:
        """Reconcile Redis population with local players; ``None`` if no presence."""
        if self.presence is None:
            return None
        return await self.presence.reconcile_population(set(self.players))
