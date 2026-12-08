"""Room engine: typed rooms, join/leave, capacity, broadcast interest, cleanup."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, field

from pydantic import BaseModel, ConfigDict

from timesio.domain.player import PlayerRuntime
from timesio.domain.session import Session
from timesio.enums import IglooPlaceType, IglooPrivacy, ModeratorLevel, RoomKind
from timesio.errors import WireError
from timesio.protocol.packets import (
    AddPlayerPacket,
    ErrorPacket,
    FollowPathPacket,
    JoinPlayerPacket,
    JoinRoomPacket,
    RemovePlayerPacket,
    SendActionPacket,
    SendEmotePacket,
    SendFramePacket,
    SendJokePacket,
    SendMascotMessagePacket,
    SendPositionPacket,
    SendSafePacket,
    SendSnowballPacket,
    SendStageLinePacket,
    SendTourGuidePacket,
    WireEncodable,
    XtPacket,
)


class RoomDefinition(BaseModel):
    """Immutable room crumb / catalog DTO at the content boundary."""

    model_config = ConfigDict(frozen=True)

    internal_id: int
    ext_id: int
    name: str
    kind: RoomKind = RoomKind.PLACE
    max_users: int = 80
    member_only: bool = False
    required_item: int | None = None
    owner_id: int | None = None
    igloo_place_type: IglooPlaceType | None = None
    privacy: IglooPrivacy = IglooPrivacy.OPEN


@dataclass
class Room:
    """In-memory room instance with occupant interest set."""

    definition: RoomDefinition
    occupants: dict[int, Session] = field(default_factory=dict)

    @property
    def internal_id(self) -> int:
        return self.definition.internal_id

    @property
    def ext_id(self) -> int:
        return self.definition.ext_id

    @property
    def kind(self) -> RoomKind:
        return self.definition.kind

    @property
    def owner_id(self) -> int | None:
        return self.definition.owner_id

    @property
    def igloo_place_type(self) -> IglooPlaceType | None:
        return self.definition.igloo_place_type

    @property
    def privacy(self) -> IglooPrivacy:
        return self.definition.privacy

    @property
    def is_igloo(self) -> bool:
        return self.kind is RoomKind.IGLOO

    def is_full(self) -> bool:
        return len(self.occupants) >= self.definition.max_users

    def add_occupant(self, session: Session) -> None:
        player = session.player
        if player is None:
            raise RuntimeError("occupant session requires a bound player")
        self.occupants[player.penguin_id] = session

    def remove_occupant(self, penguin_id: int) -> Session | None:
        return self.occupants.pop(penguin_id, None)

    def visible_occupants(self, viewer: PlayerRuntime | None = None) -> list[PlayerRuntime]:
        """Stealth mods are hidden from others' occupant lists; self still sees self."""
        result: list[PlayerRuntime] = []
        for session in self.occupants.values():
            player = session.player
            if player is None:
                continue
            if player.stealth and (viewer is None or viewer.penguin_id != player.penguin_id):
                continue
            result.append(player)
        return result

    def occupants_string(self, viewer: PlayerRuntime | None = None) -> str:
        return "%".join(p.player_string() for p in self.visible_occupants(viewer))

    def join_packets(self, player: PlayerRuntime) -> tuple[JoinRoomPacket, AddPlayerPacket]:
        """Return ``(join_room, add_player)`` packet objects for a successful join."""
        join_room = JoinRoomPacket(
            room_id=self.internal_id,
            ext_id=self.ext_id,
            occupants=self.occupants_string(viewer=player),
        )
        add_player = AddPlayerPacket(
            room_id=self.internal_id,
            player_string=player.player_string(),
        )
        return join_room, add_player

    def join_player_packet(self, player: PlayerRuntime) -> JoinPlayerPacket | None:
        """Igloo ``jp`` ack before ``jr`` when this room is an igloo instance."""
        if not self.is_igloo or self.igloo_place_type is None:
            return None
        return JoinPlayerPacket(
            room_id=self.internal_id,
            penguin_id=player.penguin_id,
            ext_id=self.ext_id,
            place_type=self.igloo_place_type,
        )

    def leave_packet(self, penguin_id: int) -> RemovePlayerPacket:
        return RemovePlayerPacket(room_id=self.internal_id, penguin_id=penguin_id)


@dataclass(slots=True)
class JoinResult:
    room: Room
    packets_to_joiner: list[str]
    packets_to_others: list[str]
    joiner_messages: list[WireEncodable] = field(default_factory=list)
    others_messages: list[WireEncodable] = field(default_factory=list)


@dataclass(slots=True)
class LeaveResult:
    room: Room | None
    packets_to_others: list[str]
    others_messages: list[WireEncodable] = field(default_factory=list)


class RoomService:
    """First-class room system — vertical-slice foundation before chat/match."""

    def __init__(self) -> None:
        self._by_ext: dict[int, Room] = {}
        self._by_internal: dict[int, Room] = {}
        self._player_room: dict[int, int] = {}  # penguin_id -> internal_id

    def register(self, definition: RoomDefinition) -> Room:
        room = Room(definition=definition)
        self._by_ext[definition.ext_id] = room
        self._by_internal[definition.internal_id] = room
        return room

    def update_or_register(self, definition: RoomDefinition) -> Room:
        """Upsert a place definition by ``ext_id``, preserving occupants.

        Live ``internal_id`` stays stable for an already-mounted place so
        occupants and ``player.room_id`` are not retargeted incorrectly.
        """
        existing = self._by_ext.get(definition.ext_id)
        if existing is None:
            return self.register(definition)
        if definition.internal_id != existing.internal_id:
            definition = definition.model_copy(update={"internal_id": existing.internal_id})
        existing.definition = definition
        return existing

    def unregister(self, ext_id: int) -> bool:
        """Drop an empty place. Occupied rooms are left alone (no kick)."""
        room = self._by_ext.get(ext_id)
        if room is None:
            return False
        if room.occupants:
            return False
        del self._by_ext[ext_id]
        self._by_internal.pop(room.internal_id, None)
        return True

    def merge_definitions(
        self,
        definitions: Sequence[RoomDefinition],
        *,
        drop_missing: bool = True,
    ) -> None:
        """Merge catalog place defs into live rooms without kicking occupants.

        New ``ext_id`` values register; existing ones update definition fields
        in place. When ``drop_missing``, catalog absences unregister **empty**
        rooms only — occupied stale places stay until vacated.
        """
        keep = {definition.ext_id for definition in definitions}
        for definition in definitions:
            self.update_or_register(definition)
        if not drop_missing:
            return
        for ext_id in list(self._by_ext):
            if ext_id not in keep:
                self.unregister(ext_id)

    def get_by_ext(self, ext_id: int) -> Room | None:
        return self._by_ext.get(ext_id)

    def get_by_internal(self, internal_id: int) -> Room | None:
        return self._by_internal.get(internal_id)

    def iter_rooms(self) -> Sequence[Room]:
        return tuple(self._by_internal.values())

    def room_of(self, penguin_id: int) -> Room | None:
        internal = self._player_room.get(penguin_id)
        if internal is None:
            return None
        return self._by_internal.get(internal)

    def validate_join(
        self,
        player: PlayerRuntime,
        room: Room,
        *,
        allow_match_arena: bool = False,
    ) -> WireError | None:
        if player.playing or player.waddling:
            return WireError.BUSY
        if room.kind is RoomKind.MATCH_ARENA and not allow_match_arena:
            return WireError.WRONG_TYPE
        if room.is_full() and player.penguin_id not in room.occupants:
            return WireError.FULL
        if (
            room.definition.member_only
            and not player.is_member
            and player.moderator == ModeratorLevel.NONE
        ):
            return WireError.MEMBER_ONLY
        required = room.definition.required_item
        if (
            required is not None
            and required not in player.inventory
            and player.moderator == ModeratorLevel.NONE
        ):
            return WireError.MISSING_ITEM
        return None

    async def join(
        self,
        session: Session,
        ext_id: int,
        *,
        x: int = 0,
        y: int = 0,
        allow_match_arena: bool = False,
    ) -> JoinResult | WireError:
        player = session.player
        if player is None:
            raise RuntimeError("join requires a bound player")

        room = self.get_by_ext(ext_id)
        if room is None:
            raise KeyError(f"unknown room ext_id={ext_id}")

        err = self.validate_join(player, room, allow_match_arena=allow_match_arena)
        if err is not None:
            return err

        current = self.room_of(player.penguin_id)
        if current is not None:
            player.previous_room_internal_id = current.internal_id

        await self.leave(session, notify=True)

        player.x = x
        player.y = y
        player.room_id = room.internal_id
        room.add_occupant(session)
        self._player_room[player.penguin_id] = room.internal_id

        join_room, add_player = room.join_packets(player)
        joiner_messages: list[WireEncodable] = []
        packets_to_joiner: list[str] = []
        jp = room.join_player_packet(player)
        if jp is not None:
            joiner_messages.append(jp)
            packets_to_joiner.append(jp.encode())
            await session.write(jp)

        packets_to_others: list[str] = []
        others_messages: list[WireEncodable] = []
        if not player.stealth:
            for other in room.occupants.values():
                if other.session_id == session.session_id:
                    continue
                packets_to_others.append(add_player.encode())
                others_messages.append(add_player)
                await other.write(add_player)

        joiner_messages.append(join_room)
        packets_to_joiner.append(join_room.encode())
        await session.write(join_room)
        return JoinResult(
            room=room,
            packets_to_joiner=packets_to_joiner,
            packets_to_others=packets_to_others,
            joiner_messages=joiner_messages,
            others_messages=others_messages,
        )

    async def resync(self, session: Session) -> list[WireEncodable]:
        """``j#grs`` — re-send place-on-add packets to the requesting client only."""
        player = session.player
        if player is None:
            return []
        room = self.room_of(player.penguin_id)
        if room is None:
            return []
        messages: list[WireEncodable] = []
        jp = room.join_player_packet(player)
        if jp is not None:
            messages.append(jp)
            await session.write(jp)
        join_room, _add = room.join_packets(player)
        messages.append(join_room)
        await session.write(join_room)
        return messages


    async def leave(self, session: Session, *, notify: bool = True) -> LeaveResult:
        player = session.player
        if player is None:
            return LeaveResult(room=None, packets_to_others=[])

        room = self.room_of(player.penguin_id)
        if room is None:
            return LeaveResult(room=None, packets_to_others=[])

        room.remove_occupant(player.penguin_id)
        self._player_room.pop(player.penguin_id, None)
        player.room_id = None

        packets: list[str] = []
        others_messages: list[WireEncodable] = []
        if notify:
            rp = room.leave_packet(player.penguin_id)
            for other in room.occupants.values():
                packets.append(rp.encode())
                others_messages.append(rp)
                await other.write(rp)
        return LeaveResult(
            room=room,
            packets_to_others=packets,
            others_messages=others_messages,
        )

    async def broadcast(
        self,
        room: Room,
        packet: str | WireEncodable,
        *,
        exclude: Session | None = None,
        include_stealth_targets: bool = True,
    ) -> list[Session]:
        """Interest = current occupants. Stealth senders are still filtered at join (`ap`)."""
        delivered: list[Session] = []
        for other in room.occupants.values():
            if exclude is not None and other.session_id == exclude.session_id:
                continue
            if not include_stealth_targets and other.player and other.player.stealth:
                continue
            await other.write(packet)
            delivered.append(other)
        return delivered

    def _require_in_room(self, session: Session) -> tuple[PlayerRuntime, Room] | None:
        player = session.player
        if player is None:
            return None
        room = self.room_of(player.penguin_id)
        if room is None:
            return None
        return player, room

    async def _broadcast_user_action(
        self,
        session: Session,
        packet: XtPacket,
        *,
        exclude_self: bool = False,
    ) -> list[Session]:
        bound = self._require_in_room(session)
        if bound is None:
            return []
        _player, room = bound
        return await self.broadcast(
            room,
            packet,
            exclude=session if exclude_self else None,
        )

    async def move(self, session: Session, x: int, y: int) -> list[Session]:
        """Update position and broadcast ``sp`` to the room (including sender)."""
        bound = self._require_in_room(session)
        if bound is None:
            return []
        player, room = bound
        player.x = x
        player.y = y
        packet = SendPositionPacket(
            room_id=room.internal_id,
            penguin_id=player.penguin_id,
            x=x,
            y=y,
        )
        return await self._broadcast_user_action(session, packet)

    async def set_frame(self, session: Session, frame: int) -> list[Session]:
        bound = self._require_in_room(session)
        if bound is None:
            return []
        player, room = bound
        player.frame = frame
        packet = SendFramePacket(
            room_id=room.internal_id,
            penguin_id=player.penguin_id,
            frame=frame,
        )
        return await self._broadcast_user_action(session, packet)

    async def send_action(self, session: Session, action_id: int) -> list[Session]:
        bound = self._require_in_room(session)
        if bound is None:
            return []
        player, room = bound
        packet = SendActionPacket(
            room_id=room.internal_id,
            penguin_id=player.penguin_id,
            action_id=action_id,
        )
        return await self._broadcast_user_action(session, packet)

    async def send_emote(self, session: Session, emote_id: int) -> list[Session]:
        bound = self._require_in_room(session)
        if bound is None:
            return []
        player, room = bound
        packet = SendEmotePacket(
            room_id=room.internal_id,
            penguin_id=player.penguin_id,
            emote_id=emote_id,
        )
        return await self._broadcast_user_action(session, packet)

    async def send_safe(self, session: Session, safe_id: int) -> list[Session]:
        bound = self._require_in_room(session)
        if bound is None:
            return []
        player, room = bound
        packet = SendSafePacket(
            room_id=room.internal_id,
            penguin_id=player.penguin_id,
            safe_id=safe_id,
        )
        return await self._broadcast_user_action(session, packet)

    async def send_snowball(self, session: Session, x: int, y: int) -> list[Session]:
        bound = self._require_in_room(session)
        if bound is None:
            return []
        player, room = bound
        packet = SendSnowballPacket(
            room_id=room.internal_id,
            penguin_id=player.penguin_id,
            x=x,
            y=y,
        )
        return await self._broadcast_user_action(session, packet)

    async def send_mascot_message(
        self, session: Session, message_id: int
    ) -> list[Session]:
        """Broadcast ``sma`` only when the sender is a mascot (moderator level 3)."""
        bound = self._require_in_room(session)
        if bound is None:
            return []
        player, room = bound
        if not player.mascot:
            return []
        packet = SendMascotMessagePacket(
            room_id=room.internal_id,
            penguin_id=player.penguin_id,
            message_id=message_id,
        )
        return await self._broadcast_user_action(session, packet)

    async def send_joke(self, session: Session, joke_id: int) -> list[Session]:
        bound = self._require_in_room(session)
        if bound is None:
            return []
        player, room = bound
        packet = SendJokePacket(
            room_id=room.internal_id,
            penguin_id=player.penguin_id,
            joke_id=joke_id,
        )
        return await self._broadcast_user_action(session, packet)

    async def send_stage_line(self, session: Session, line_id: int) -> list[Session]:
        bound = self._require_in_room(session)
        if bound is None:
            return []
        player, room = bound
        packet = SendStageLinePacket(
            room_id=room.internal_id,
            penguin_id=player.penguin_id,
            line_id=line_id,
        )
        return await self._broadcast_user_action(session, packet)

    async def send_tour_guide(
        self, session: Session, message_id: int
    ) -> list[Session]:
        bound = self._require_in_room(session)
        if bound is None:
            return []
        player, room = bound
        packet = SendTourGuidePacket(
            room_id=room.internal_id,
            penguin_id=player.penguin_id,
            message_id=message_id,
        )
        return await self._broadcast_user_action(session, packet)

    async def follow_path(self, session: Session, path_id: int) -> list[Session]:
        bound = self._require_in_room(session)
        if bound is None:
            return []
        player, room = bound
        packet = FollowPathPacket(
            room_id=room.internal_id,
            penguin_id=player.penguin_id,
            path_id=path_id,
        )
        return await self._broadcast_user_action(session, packet)

    async def disconnect(self, session: Session) -> LeaveResult:
        """Room half of disconnect cleanup (world also leaves match/waddle first)."""
        result = await self.leave(session, notify=True)
        session.closed = True
        return result

    def error_packet(self, code: WireError, room_id: int = -1) -> str:
        return code.packet(room_id=room_id)

    def error_message(self, code: WireError, room_id: int = -1) -> ErrorPacket:
        return code.as_packet(room_id=room_id)
