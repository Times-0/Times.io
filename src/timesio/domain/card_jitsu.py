"""Card-Jitsu mat session service — matchmaking, Sensei join, igloo mats.

Beyond Sensei ``ni#`` rank/card queries ([#31](https://github.com/Times-0/Times.io/pull/31)):
typed ``z#jmm`` / ``lmm`` / ``jsen`` / ``gwcj`` surfaces that bind temporary
waddles to :class:`~timesio.domain.match_rules.card_jitsu.CardJitsuMatchRules`
(color-bank win + deal/hand + power-card effects; Fire/Water/Snow boards deferred).

Dojo Court mats ``310–313`` live on :class:`~timesio.domain.table.TableService`
(same ``jt`` → ``jz`` → ``sz`` → ``zm`` loop as Find Four / Mancala). Temporary
Sensei / matchmaking / igloo mats stay on :class:`~timesio.domain.match.MatchService`.

Fire Sensei room ``953`` + Dojo Fire mats ``400–403`` (remapped off Timeline
``300–303``) bind :class:`~timesio.domain.match_rules.card_jitsu_fire.CardJitsuFireMatchRules`
with arena ``997`` / ``cjms`` start — full Fire board stays deferred.

Water Sensei room ``954`` + Dojo Water mats ``410–413`` (remapped off Timeline
``300–303``; clear of Fire ``400–403``) bind
:class:`~timesio.domain.match_rules.card_jitsu_water.CardJitsuWaterMatchRules`
with arena ``995`` / ``cjms`` start and waterfall board ``z#zm`` semantics.

Clean-room: Timeline + Club Penguin wiki as primary behavior oracle; MIT
Houdini contracts secondary (no Timeline GPL copied).
"""

from __future__ import annotations

from dataclasses import dataclass, field

from timesio.domain.match import Match, MatchService, Participant, WaddleDefinition
from timesio.domain.match_rules.card_jitsu_fire import (
    CARD_JITSU_FIRE_ARENA_EXT_ID,
    DOJO_FIRE_EXT_ID,
    FIRE_MAT_DEFS,
    FIRE_MAT_WADDLE_IDS,
    FIRE_SENSEI_ROOM_EXT_ID,
)
from timesio.domain.match_rules.card_jitsu_water import (
    CARD_JITSU_WATER_ARENA_EXT_ID,
    DOJO_WATER_EXT_ID,
    WATER_MAT_DEFS,
    WATER_MAT_WADDLE_IDS,
    WATER_SENSEI_ROOM_EXT_ID,
)
from timesio.domain.room import RoomService
from timesio.domain.session import Session
from timesio.enums import MatchKind, MatchRulesKey
from timesio.errors import DomainError, WireError
from timesio.protocol.packets import (
    JoinCardMatchmakingPacket,
    StartCardMatchPacket,
    TickCardMatchmakingPacket,
    WireEncodable,
)

# Houdini Sensei / Card-Jitsu room + arena ext ids (content hydrate may override).
SENSEI_ROOM_EXT_ID = 951
CARD_JITSU_ARENA_EXT_ID = 998
DOJO_COURT_EXT_ID = 320
# Dojo Court mats — TableService ids (outside Ski Hill sled waddles 100–103,
# igloo clamp 200–300, and Cove Treasure Hunt tables 300–307).
DOJO_MAT_TABLE_IDS: tuple[int, ...] = (310, 311, 312, 313)
# Back-compat alias used by older call sites / docs.
DOJO_MAT_WADDLE_IDS: tuple[int, ...] = DOJO_MAT_TABLE_IDS
CARD_JITSU_MAT_WADDLE_MIN = 200
CARD_JITSU_MAT_WADDLE_MAX = 300
SENSEI_NPC_PENGUIN_ID = -1
SENSEI_NPC_NICKNAME = "Sensei"
DEFAULT_MATCHMAKING_TICK = 10


class CardJitsuError(DomainError):
    """Card-Jitsu mat domain failure with an optional wire mapping."""

    def __init__(self, message: str, *, wire: WireError | None = None) -> None:
        self.wire = wire
        super().__init__(message)


@dataclass(slots=True)
class CardMatchmakingSeat:
    """One queued seeker in the in-world Card-Jitsu matchmaking stub."""

    penguin_id: int
    nickname: str
    color: int
    tick: int = DEFAULT_MATCHMAKING_TICK
    session: Session | None = None


@dataclass
class CardJitsuMatService:
    """In-world Card-Jitsu mat / matchmaking stub (not the deferred cluster)."""

    matches: MatchService
    rooms: RoomService
    queue: list[CardMatchmakingSeat] = field(default_factory=list)
    _by_penguin: dict[int, CardMatchmakingSeat] = field(default_factory=dict)
    _next_temp_waddle: int = 10_000

    def clamp_mat_waddle_id(self, waddle_id: int) -> int:
        """Houdini clamps igloo mat ids to ``[200, 300]``."""
        return max(CARD_JITSU_MAT_WADDLE_MIN, min(CARD_JITSU_MAT_WADDLE_MAX, int(waddle_id)))

    def _alloc_temp_waddle_id(self) -> int:
        waddle_id = self._next_temp_waddle
        self._next_temp_waddle += 1
        return waddle_id

    def ensure_card_mat(
        self,
        *,
        waddle_id: int,
        room_ext_id: int,
    ) -> Match:
        """Register (or return) a 2-seat Card-Jitsu mat for an igloo / Dojo seat."""
        clamped = self.clamp_mat_waddle_id(waddle_id)
        existing = self.matches.get(clamped)
        if existing is not None:
            return existing
        return self.matches.register(
            WaddleDefinition(
                waddle_id=clamped,
                room_ext_id=room_ext_id,
                seat_count=2,
                kind=MatchKind.WADDLE,
                arena_ext_id=CARD_JITSU_ARENA_EXT_ID,
                rules_key=MatchRulesKey.CARD_JITSU.value,
            )
        )

    def seed_dojo_mats(self) -> None:
        """No-op: Dojo mats ``310–313`` seed via :meth:`TableService.seed_default_tables`.

        Kept so WorldEngine / older call sites stay stable after the table-loop
        move (Find Four / Mancala architecture). Igloo mats still use
        :meth:`ensure_card_mat` on MatchService.
        """
        return None

    def seed_fire_mats(self) -> None:
        """Seed Dojo Fire waddles ``400–403`` → arena ``997`` (Fire rules)."""
        for waddle_id, seat_count in FIRE_MAT_DEFS:
            existing = self.matches.get(waddle_id)
            if existing is not None:
                continue
            self.matches.register(
                WaddleDefinition(
                    waddle_id=waddle_id,
                    room_ext_id=DOJO_FIRE_EXT_ID,
                    seat_count=seat_count,
                    kind=MatchKind.WADDLE,
                    arena_ext_id=CARD_JITSU_FIRE_ARENA_EXT_ID,
                    rules_key=MatchRulesKey.CARD_JITSU_FIRE.value,
                )
            )

    def seed_water_mats(self) -> None:
        """Seed Dojo Water waddles ``410–413`` → arena ``995`` (Water rules)."""
        for waddle_id, seat_count in WATER_MAT_DEFS:
            existing = self.matches.get(waddle_id)
            if existing is not None:
                continue
            self.matches.register(
                WaddleDefinition(
                    waddle_id=waddle_id,
                    room_ext_id=DOJO_WATER_EXT_ID,
                    seat_count=seat_count,
                    kind=MatchKind.WADDLE,
                    arena_ext_id=CARD_JITSU_WATER_ARENA_EXT_ID,
                    rules_key=MatchRulesKey.CARD_JITSU_WATER.value,
                )
            )

    async def join_matchmaking(self, session: Session) -> list[WireEncodable]:
        """``z#jmm`` — enqueue for Card-Jitsu; pair when two seekers are ready."""
        player = session.player
        if player is None:
            raise CardJitsuError("join_matchmaking requires a bound player")
        if player.penguin_id in self._by_penguin:
            seat = self._by_penguin[player.penguin_id]
            return [
                JoinCardMatchmakingPacket(nickname=seat.nickname),
                TickCardMatchmakingPacket(
                    tick=seat.tick,
                    nicknames=(seat.nickname,),
                ),
            ]

        seat = CardMatchmakingSeat(
            penguin_id=player.penguin_id,
            nickname=player.nickname,
            color=player.color,
            session=session,
        )
        self.queue.append(seat)
        self._by_penguin[player.penguin_id] = seat
        messages: list[WireEncodable] = [
            JoinCardMatchmakingPacket(nickname=player.nickname),
        ]

        if len(self.queue) >= 2:
            paired = self.queue[:2]
            self.queue = self.queue[2:]
            for item in paired:
                self._by_penguin.pop(item.penguin_id, None)
            messages.extend(await self._start_matched_game(paired))
        else:
            messages.append(
                TickCardMatchmakingPacket(
                    tick=seat.tick,
                    nicknames=(seat.nickname,),
                )
            )
        return messages

    async def leave_matchmaking(self, session: Session) -> None:
        """``z#lmm`` — drop from the Card-Jitsu queue (silent)."""
        player = session.player
        if player is None:
            return
        seat = self._by_penguin.pop(player.penguin_id, None)
        if seat is None:
            return
        self.queue = [item for item in self.queue if item.penguin_id != player.penguin_id]

    async def join_sensei_match(self, session: Session) -> list[WireEncodable]:
        """``z#jsen`` — classic / Fire / Water Sensei rooms; else silent."""
        player = session.player
        if player is None:
            raise CardJitsuError("join_sensei_match requires a bound player")

        room = self.rooms.room_of(player.penguin_id)
        if room is None:
            return []
        if room.ext_id == SENSEI_ROOM_EXT_ID:
            arena_ext_id = CARD_JITSU_ARENA_EXT_ID
            rules_key = MatchRulesKey.CARD_JITSU.value
        elif room.ext_id == FIRE_SENSEI_ROOM_EXT_ID:
            arena_ext_id = CARD_JITSU_FIRE_ARENA_EXT_ID
            rules_key = MatchRulesKey.CARD_JITSU_FIRE.value
        elif room.ext_id == WATER_SENSEI_ROOM_EXT_ID:
            arena_ext_id = CARD_JITSU_WATER_ARENA_EXT_ID
            rules_key = MatchRulesKey.CARD_JITSU_WATER.value
        else:
            # Timeline: ``jsen`` is room-gated; ignore outside Sensei rooms.
            return []

        waddle_id = self._alloc_temp_waddle_id()
        match = self.matches.register(
            WaddleDefinition(
                waddle_id=waddle_id,
                room_ext_id=arena_ext_id,
                seat_count=2,
                kind=MatchKind.WADDLE,
                arena_ext_id=arena_ext_id,
                rules_key=rules_key,
            )
        )
        # Seat 0 = Sensei NPC; player joins via ``w#jx`` / waddle path afterward.
        match.seats[0].occupant = Participant.npc(
            penguin_id=SENSEI_NPC_PENGUIN_ID,
            nickname=SENSEI_NPC_NICKNAME,
        )
        roster = f"{player.nickname}|{player.color}"
        return [
            StartCardMatchPacket(
                room_ext_id=arena_ext_id,
                waddle_id=waddle_id,
                seat_count=1,
                tick=0,
                roster=(roster,),
            )
        ]

    async def _start_matched_game(
        self,
        paired: list[CardMatchmakingSeat],
    ) -> list[WireEncodable]:
        waddle_id = self._alloc_temp_waddle_id()
        self.matches.register(
            WaddleDefinition(
                waddle_id=waddle_id,
                room_ext_id=CARD_JITSU_ARENA_EXT_ID,
                seat_count=len(paired),
                kind=MatchKind.WADDLE,
                arena_ext_id=CARD_JITSU_ARENA_EXT_ID,
                rules_key=MatchRulesKey.CARD_JITSU.value,
            )
        )
        nicknames = tuple(f"{seat.nickname}|{seat.color}" for seat in paired)
        tick = min(seat.tick for seat in paired)
        packet = StartCardMatchPacket(
            room_ext_id=CARD_JITSU_ARENA_EXT_ID,
            waddle_id=waddle_id,
            seat_count=len(paired),
            tick=tick,
            roster=nicknames,
        )
        # Fan-out ``scard`` to every paired peer (including the caller).
        for seat in paired:
            if seat.session is not None:
                await seat.session.write(packet)
        return [packet]


__all__ = [
    "CARD_JITSU_ARENA_EXT_ID",
    "CARD_JITSU_FIRE_ARENA_EXT_ID",
    "CARD_JITSU_MAT_WADDLE_MAX",
    "CARD_JITSU_MAT_WADDLE_MIN",
    "CARD_JITSU_WATER_ARENA_EXT_ID",
    "DEFAULT_MATCHMAKING_TICK",
    "DOJO_COURT_EXT_ID",
    "DOJO_FIRE_EXT_ID",
    "DOJO_MAT_TABLE_IDS",
    "DOJO_MAT_WADDLE_IDS",
    "DOJO_WATER_EXT_ID",
    "FIRE_MAT_DEFS",
    "FIRE_MAT_WADDLE_IDS",
    "FIRE_SENSEI_ROOM_EXT_ID",
    "SENSEI_NPC_NICKNAME",
    "SENSEI_NPC_PENGUIN_ID",
    "SENSEI_ROOM_EXT_ID",
    "WATER_MAT_DEFS",
    "WATER_MAT_WADDLE_IDS",
    "WATER_SENSEI_ROOM_EXT_ID",
    "CardJitsuError",
    "CardJitsuMatService",
    "CardMatchmakingSeat",
]
