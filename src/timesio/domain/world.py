"""World engine: capacity, join-server spine, routes into RoomService."""

from __future__ import annotations

from dataclasses import dataclass, field

from timesio.domain.player import PlayerRuntime
from timesio.domain.room import JoinResult, RoomDefinition, RoomService
from timesio.domain.session import Session
from timesio.enums import ConnectionPhase, RoomKind
from timesio.errors import WireError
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

    def __post_init__(self) -> None:
        if not self.rooms.get_by_ext(self.default_room_ext_id):
            self.seed_default_places()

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

    @property
    def population(self) -> int:
        return len(self.players)

    def is_full(self) -> bool:
        return self.population >= self.capacity

    def attach_session(self, session: Session, player: PlayerRuntime) -> WireEncodable | None:
        """Bind player to session; reject when world at capacity (wire ``e`` 211)."""
        if self.is_full() and player.penguin_id not in self.players:
            return WireError.WORLD_FULL.as_packet()
        if player.penguin_id in self.players:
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
            JoinServerPacket(penguin_id=player.penguin_id),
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
        session.phase = ConnectionPhase.WORLD
        return packets

    async def disconnect(self, session: Session) -> None:
        await self.rooms.disconnect(session)
        self.sessions.pop(session.session_id, None)
        if session.player is not None:
            self.players.pop(session.player.penguin_id, None)
        session.closed = True
