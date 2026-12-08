"""Igloo join spine: ensure live rooms, privacy gates, jump-info payload."""

from __future__ import annotations

import json
from collections.abc import Mapping
from dataclasses import dataclass, field

from timesio.domain.player import PlayerRuntime
from timesio.domain.room import JoinResult, Room, RoomDefinition, RoomService
from timesio.domain.session import Session
from timesio.enums import IglooPlaceType, IglooPrivacy, ModeratorLevel, RoomKind
from timesio.errors import WireError
from timesio.protocol.adapters.igloo import (
    IGLOO_EXT_ID_OFFSET,
    ext_id_for_place,
)
from timesio.protocol.packets import GetJoinedIglooPacket, WireEncodable


@dataclass(slots=True, frozen=True)
class JumpInfoWorld:
    """One world bucket in the ``gji`` JSON payload."""

    world_id: str
    room_ext_ids: tuple[int, ...] = ()
    online_friend_refs: tuple[int, ...] = ()
    offline_friend_refs: tuple[int, ...] = ()

    def as_wire_dict(self) -> dict[str, object]:
        return {
            "w": self.world_id,
            "r": list(self.room_ext_ids),
            "o": list(self.online_friend_refs),
            "c": list(self.offline_friend_refs),
        }


@dataclass
class IglooService:
    """Dynamic igloo / backyard rooms on top of ``RoomService``."""

    rooms: RoomService
    world_id: str = "1"
    default_max_users: int = 100
    backyard_max_users: int = 150
    _by_owner: dict[tuple[int, IglooPlaceType], int] = field(default_factory=dict)

    def bind_rooms(self, rooms: RoomService) -> None:
        self.rooms = rooms
        self._by_owner.clear()
        for room in rooms.iter_rooms():
            if room.is_igloo and room.owner_id is not None and room.igloo_place_type is not None:
                self._by_owner[(room.owner_id, room.igloo_place_type)] = room.internal_id

    def get(
        self,
        owner_id: int,
        place_type: IglooPlaceType = IglooPlaceType.IGLOO,
    ) -> Room | None:
        internal = self._by_owner.get((owner_id, place_type))
        if internal is None:
            return None
        return self.rooms.get_by_internal(internal)

    def ensure(
        self,
        owner_id: int,
        *,
        place_type: IglooPlaceType = IglooPlaceType.IGLOO,
        nickname: str | None = None,
        privacy: IglooPrivacy = IglooPrivacy.OPEN,
    ) -> Room:
        """Create or return the live igloo/backyard instance for ``owner_id``."""
        existing = self.get(owner_id, place_type)
        if existing is not None:
            return existing

        ext_id = ext_id_for_place(owner_id, place_type)
        # Single live instance: keep internal_id == ext_id (room-id preference).
        internal_id = ext_id
        label = nickname or str(owner_id)
        if place_type is IglooPlaceType.BACKYARD:
            name = f"{label}'s Backyard"
            max_users = self.backyard_max_users
        else:
            name = f"{label}'s Igloo"
            max_users = self.default_max_users

        definition = RoomDefinition(
            internal_id=internal_id,
            ext_id=ext_id,
            name=name,
            kind=RoomKind.IGLOO,
            max_users=max_users,
            owner_id=owner_id,
            igloo_place_type=place_type,
            privacy=privacy,
        )
        room = self.rooms.register(definition)
        self._by_owner[(owner_id, place_type)] = room.internal_id
        return room

    def set_privacy(
        self,
        owner_id: int,
        privacy: IglooPrivacy,
        *,
        place_type: IglooPlaceType = IglooPlaceType.IGLOO,
    ) -> Room | None:
        room = self.get(owner_id, place_type)
        if room is None:
            return None
        room.definition = room.definition.model_copy(update={"privacy": privacy})
        return room

    def can_enter(self, player: PlayerRuntime, room: Room) -> bool:
        """Closed-igloo gate: owner, friend of owner, or moderator; else deny."""
        if not room.is_igloo:
            return True
        owner_id = room.owner_id
        if owner_id is None:
            return True
        if player.penguin_id == owner_id:
            return True
        if player.moderator != ModeratorLevel.NONE:
            return True
        if room.privacy is IglooPrivacy.OPEN:
            return True
        return bool(room.privacy is IglooPrivacy.FRIENDS and owner_id in player.friend_ids)

    def can_enter_backyard(self, player: PlayerRuntime, igloo: Room) -> bool:
        """Backyard only for the owner, and only when currently in that igloo."""
        if igloo.owner_id is None or player.penguin_id != igloo.owner_id:
            return False
        return player.room_id == igloo.internal_id

    async def join_player(
        self,
        session: Session,
        owner_id: int,
        place_type: IglooPlaceType,
        *,
        nickname: str | None = None,
        privacy: IglooPrivacy = IglooPrivacy.OPEN,
        x: int = 0,
        y: int = 0,
    ) -> JoinResult | WireError | None:
        """``j#jp`` domain path. ``None`` = silent access deny (stay in place)."""
        player = session.player
        if player is None:
            raise RuntimeError("join_player requires a bound player")

        if player.playing or player.waddling:
            return WireError.BUSY

        if place_type is IglooPlaceType.BACKYARD:
            igloo = self.ensure(
                owner_id,
                place_type=IglooPlaceType.IGLOO,
                nickname=nickname,
                privacy=privacy,
            )
            if not self.can_enter_backyard(player, igloo):
                return None
            room = self.ensure(
                owner_id,
                place_type=IglooPlaceType.BACKYARD,
                nickname=nickname,
                privacy=IglooPrivacy.OPEN,
            )
        else:
            room = self.ensure(
                owner_id,
                place_type=IglooPlaceType.IGLOO,
                nickname=nickname,
                privacy=privacy,
            )
            if not self.can_enter(player, room):
                return None

        return await self.rooms.join(session, room.ext_id, x=x, y=y)

    def build_jump_info(
        self,
        player: PlayerRuntime,
        online_by_id: Mapping[int, Session],
    ) -> list[JumpInfoWorld]:
        """Friend jump buckets for ``j#gji`` (Friends-cp still deferred)."""
        online_refs: list[int] = []
        room_exts: list[int] = []
        offline_refs: list[int] = []
        seen_rooms: set[int] = set()

        for friend_id in sorted(player.friend_ids):
            ref = friend_id + IGLOO_EXT_ID_OFFSET
            friend_session = online_by_id.get(friend_id)
            if friend_session is None or friend_session.player is None:
                offline_refs.append(ref)
                continue
            online_refs.append(ref)
            room = self.rooms.room_of(friend_id)
            if room is not None and room.ext_id not in seen_rooms:
                seen_rooms.add(room.ext_id)
                room_exts.append(room.ext_id)

        return [
            JumpInfoWorld(
                world_id=self.world_id,
                room_ext_ids=tuple(room_exts),
                online_friend_refs=tuple(online_refs),
                offline_friend_refs=tuple(offline_refs),
            )
        ]

    def jump_info_json(
        self,
        player: PlayerRuntime,
        online_by_id: Mapping[int, Session],
    ) -> str:
        buckets = self.build_jump_info(player, online_by_id)
        return json.dumps([bucket.as_wire_dict() for bucket in buckets], separators=(",", ":"))

    def jump_info_packet(
        self,
        player: PlayerRuntime,
        online_by_id: Mapping[int, Session],
        *,
        room_id: int = -1,
    ) -> GetJoinedIglooPacket:
        return GetJoinedIglooPacket(
            payload=self.jump_info_json(player, online_by_id),
            room_id=room_id,
        )

    async def send_jump_info(
        self,
        session: Session,
        online_by_id: Mapping[int, Session],
    ) -> WireEncodable | None:
        player = session.player
        if player is None:
            return None
        room_id = player.room_id if player.room_id is not None else -1
        packet = self.jump_info_packet(player, online_by_id, room_id=room_id)
        await session.write(packet)
        return packet


__all__ = ["IglooService", "JumpInfoWorld"]
