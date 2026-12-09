"""Table seat engine + active table-match XT loop (Find Four / Mancala / Card-Jitsu / …).

Clean-room behavior from Timeline table / Card-Jitsu ``joinGame`` logic + Club
Penguin wiki / protocol inventory as primary; MIT Houdini ``RoomTable`` +
Connect Four / Mancala / Card-Jitsu secondary (not GPL Timeline source).

Seat population: ``a#jt`` / ``lt`` / ``gt`` (``jt`` / ``ut`` / ``lt``).
Active loop: ``z#jz`` → ``jz`` / ``uz``; when both seats have joined → ``sz``
(``FindFour`` / ``Mancala`` / ``CardJitsu`` / …); moves via ``z#zm`` / ``z#gz``;
leave / disconnect mid-match → ``cz`` + settle ``zo``. Tables do **not**
auto-start on seat fill (unlike waddles) — both players must send ``jz``.
Coffee Shop ``1–2`` bind Find Four; Book Room ``100–104`` bind Mancala;
Dojo Court mats ``310–313`` bind Card-Jitsu (stay in host room; no arena).
"""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field

from pydantic import BaseModel, ConfigDict, Field

from timesio.domain.economy import EconomyService, MemoryEconomyStore
from timesio.domain.match import (
    Match,
    MatchInputResult,
    MatchRules,
    MatchSettler,
    MatchSettleResult,
    Participant,
    WaddleDefinition,
    get_match_rules,
)
from timesio.domain.room import RoomService
from timesio.domain.session import Session
from timesio.enums import (
    MatchFailureKind,
    MatchKind,
    MatchPhase,
    MatchRulesKey,
)
from timesio.errors import MatchError, WireError
from timesio.protocol.packets import (
    CloseTableGamePacket,
    GameMovePacket,
    GameOverPacket,
    GameStatePacket,
    GetTablesPacket,
    JoinTableGamePacket,
    JoinTablePacket,
    LeaveTablePacket,
    StartTableGamePacket,
    UpdateTableGamePacket,
    UpdateTablePacket,
    WireEncodable,
)

# Timeline ``sz`` name tokens (Houdini emits bare ``sz`` as secondary).
_TABLE_GAME_WIRE_NAMES: Mapping[str, str] = {
    MatchRulesKey.FIND_FOUR.value: "FindFour",
    MatchRulesKey.MANCALA.value: "Mancala",
    MatchRulesKey.CARD_JITSU.value: "CardJitsu",
    MatchRulesKey.TREASURE_HUNT.value: "TreasureHunt",
}


def table_game_wire_name(rules_key: str) -> str:
    """Wire name for ``sz`` from a table ``rules_key``."""
    return _TABLE_GAME_WIRE_NAMES.get(rules_key, rules_key)


class TableDefinition(BaseModel):
    """Immutable table mat definition at the content boundary."""

    model_config = ConfigDict(frozen=True)

    table_id: int = Field(ge=1)
    room_ext_id: int = Field(ge=1)
    seat_count: int = Field(default=2, ge=1)
    kind: MatchKind = MatchKind.TABLE
    rules_key: str = MatchRulesKey.STUB.value


@dataclass(slots=True)
class TableSeat:
    """One occupied seat at a table (append-ordered occupancy)."""

    penguin_id: int
    nickname: str
    session: Session
    game_joined: bool = False


@dataclass
class GameTable:
    """Live table instance with ordered seats + bound match rules."""

    definition: TableDefinition
    seats: list[TableSeat] = field(default_factory=list)
    host_room_internal_id: int | None = None
    rules: MatchRules = field(default_factory=lambda: get_match_rules(MatchRulesKey.STUB.value))
    active_match: Match | None = None

    @property
    def table_id(self) -> int:
        return self.definition.table_id

    @property
    def occupied_count(self) -> int:
        return len(self.seats)

    @property
    def rules_key(self) -> str:
        return self.definition.rules_key

    @property
    def phase(self) -> MatchPhase:
        if self.active_match is not None:
            return self.active_match.phase
        if any(seat.game_joined for seat in self.seats):
            return MatchPhase.READY
        return MatchPhase.LOBBY

    def is_full(self) -> bool:
        return self.occupied_count >= self.definition.seat_count

    def seat_of_penguin(self, penguin_id: int) -> int | None:
        for index, seat in enumerate(self.seats):
            if seat.penguin_id == penguin_id:
                return index
        return None

    def nicknames(self) -> tuple[str, ...]:
        return tuple(seat.nickname for seat in self.seats)

    def population_entry(self) -> str:
        """Wire token ``table_id|name1,name2`` for ``gt``."""
        names = ",".join(self.nicknames())
        return f"{self.table_id}|{names}"

    def game_joined_count(self) -> int:
        return sum(1 for seat in self.seats if seat.game_joined)


@dataclass(slots=True, frozen=True)
class TableJoinResult:
    table: GameTable
    seat_index: int
    joiner_messages: list[WireEncodable]
    room_messages: list[WireEncodable]


@dataclass(slots=True, frozen=True)
class TableLeaveResult:
    table: GameTable | None
    seat_index: int | None
    messages_to_leaver: list[WireEncodable]
    room_messages: list[WireEncodable]


@dataclass(slots=True, frozen=True)
class TableJoinGameResult:
    """Outcome of ``z#jz`` — enter active table game from a seat."""

    table: GameTable
    seat_index: int
    started: bool
    joiner_messages: list[WireEncodable]
    table_messages: list[WireEncodable]
    start_messages: list[WireEncodable] = field(default_factory=list)


@dataclass(slots=True, frozen=True)
class TableMoveResult:
    table: GameTable
    input: MatchInputResult
    settled: list[MatchSettleResult] = field(default_factory=list)
    messages: list[WireEncodable] = field(default_factory=list)


class TableService:
    """Typed in-memory table seats + active match session (MVP)."""

    def __init__(
        self,
        rooms: RoomService,
        *,
        rules_lookup: Callable[[str], MatchRules] | None = None,
        economy: EconomyService | None = None,
        settler: MatchSettler | None = None,
    ) -> None:
        self.rooms = rooms
        self.rules_lookup: Callable[[str], MatchRules] = rules_lookup or get_match_rules
        self.economy = economy or EconomyService(store=MemoryEconomyStore())
        self.settler = settler or MatchSettler(economy=self.economy)
        self._definitions: dict[int, TableDefinition] = {}
        self._tables: dict[int, GameTable] = {}
        self._by_penguin: dict[int, int] = {}

    def bind_rooms(self, rooms: RoomService) -> None:
        """Re-bind after ``WorldEngine.hydrate_places(replace=True)``."""
        self.rooms = rooms

    def bind_rules_lookup(self, lookup: Callable[[str], MatchRules] | None) -> None:
        """Point table registration at a trusted module-registry lookup."""
        self.rules_lookup = lookup or get_match_rules

    def bind_economy(self, economy: EconomyService) -> None:
        """Re-bind coin settle after world economy remount."""
        self.economy = economy
        self.settler = MatchSettler(economy=economy)

    def register(self, definition: TableDefinition) -> GameTable:
        self._definitions[definition.table_id] = definition
        table = GameTable(
            definition=definition,
            rules=self.rules_lookup(definition.rules_key),
        )
        self._tables[definition.table_id] = table
        return table

    def get(self, table_id: int) -> GameTable | None:
        return self._tables.get(table_id)

    def table_of(self, penguin_id: int) -> GameTable | None:
        table_id = self._by_penguin.get(penguin_id)
        if table_id is None:
            return None
        return self._tables.get(table_id)

    def tables_in_room(self, room_ext_id: int) -> Sequence[GameTable]:
        return tuple(
            table for table in self._tables.values() if table.definition.room_ext_id == room_ext_id
        )

    def seed_default_tables(self) -> None:
        """Coffee Shop Find Four + Book Room Mancala + Dojo Card-Jitsu mats."""
        if 1 not in self._definitions:
            self.register(
                TableDefinition(
                    table_id=1,
                    room_ext_id=110,
                    seat_count=2,
                    rules_key=MatchRulesKey.FIND_FOUR.value,
                )
            )
        if 2 not in self._definitions:
            self.register(
                TableDefinition(
                    table_id=2,
                    room_ext_id=110,
                    seat_count=2,
                    rules_key=MatchRulesKey.FIND_FOUR.value,
                )
            )
        # Book Room tables 100–104 (classic CP / Houdini room_table ids).
        for table_id in range(100, 105):
            if table_id not in self._definitions:
                self.register(
                    TableDefinition(
                        table_id=table_id,
                        room_ext_id=111,
                        seat_count=2,
                        rules_key=MatchRulesKey.MANCALA.value,
                    )
                )
        # Cove Treasure Hunt tables 300–307 (classic CP / Houdini room_table ids).
        from timesio.domain.match_rules.treasure_hunt import COVE_EXT_ID, TREASURE_HUNT_TABLE_IDS

        for table_id in TREASURE_HUNT_TABLE_IDS:
            if table_id not in self._definitions:
                self.register(
                    TableDefinition(
                        table_id=table_id,
                        room_ext_id=COVE_EXT_ID,
                        seat_count=2,
                        rules_key=MatchRulesKey.TREASURE_HUNT.value,
                    )
                )
        # Dojo Court Card-Jitsu mats 310–313 (Timeline CJ mats as table loop).
        from timesio.domain.card_jitsu import DOJO_COURT_EXT_ID, DOJO_MAT_TABLE_IDS

        for table_id in DOJO_MAT_TABLE_IDS:
            if table_id not in self._definitions:
                self.register(
                    TableDefinition(
                        table_id=table_id,
                        room_ext_id=DOJO_COURT_EXT_ID,
                        seat_count=2,
                        rules_key=MatchRulesKey.CARD_JITSU.value,
                    )
                )

    def update_table_packet(self, table: GameTable, room_id: int) -> UpdateTablePacket:
        return UpdateTablePacket(
            room_id=room_id,
            table_id=table.table_id,
            player_count=table.occupied_count,
        )

    async def join_table(self, session: Session, table_id: int) -> TableJoinResult | MatchError:
        player = session.player
        if player is None:
            raise RuntimeError("join_table requires a bound player")

        table = self._tables.get(table_id)
        if table is None:
            return MatchError(MatchFailureKind.UNKNOWN_TABLE)

        if (
            player.playing
            or player.waddling
            or player.table_id is not None
            or player.penguin_id in self._by_penguin
        ):
            return MatchError(MatchFailureKind.BUSY, wire=WireError.BUSY)

        if table.active_match is not None and table.active_match.phase is MatchPhase.ACTIVE:
            return MatchError(MatchFailureKind.WRONG_PHASE, wire=WireError.BUSY)

        room = self.rooms.room_of(player.penguin_id)
        if room is None or room.ext_id != table.definition.room_ext_id:
            return MatchError(MatchFailureKind.WRONG_ROOM)

        if table.is_full():
            return MatchError(MatchFailureKind.SEAT_FULL, wire=WireError.FULL)

        seat = TableSeat(
            penguin_id=player.penguin_id,
            nickname=player.nickname,
            session=session,
        )
        table.seats.append(seat)
        seat_index = len(table.seats) - 1
        player.table_id = table_id
        self._by_penguin[player.penguin_id] = table_id
        table.host_room_internal_id = room.internal_id

        # Classic clients expect a 1-based seat token on ``jt``.
        join_pkt = JoinTablePacket(
            room_id=room.internal_id,
            table_id=table_id,
            seat=seat_index + 1,
        )
        update_pkt = self.update_table_packet(table, room.internal_id)
        await session.write(join_pkt)
        await self.rooms.broadcast(room, update_pkt)

        return TableJoinResult(
            table=table,
            seat_index=seat_index,
            joiner_messages=[join_pkt],
            room_messages=[update_pkt],
        )

    async def join_table_game(self, session: Session) -> TableJoinGameResult | MatchError:
        """``z#jz`` — move from table seat into the active game (Timeline primary)."""
        player = session.player
        if player is None:
            raise RuntimeError("join_table_game requires a bound player")

        table = self.table_of(player.penguin_id)
        if table is None:
            return MatchError(MatchFailureKind.NOT_SEATED)

        seat_index = table.seat_of_penguin(player.penguin_id)
        if seat_index is None:
            return MatchError(MatchFailureKind.NOT_SEATED)

        if table.active_match is not None and table.active_match.phase is MatchPhase.ACTIVE:
            return MatchError(MatchFailureKind.WRONG_PHASE, wire=WireError.BUSY)

        seat = table.seats[seat_index]
        if seat.game_joined:
            # Idempotent re-ack of seat for late client retries.
            join_pkt = JoinTableGamePacket(seat_index=seat_index)
            await session.write(join_pkt)
            return TableJoinGameResult(
                table=table,
                seat_index=seat_index,
                started=False,
                joiner_messages=[join_pkt],
                table_messages=[],
            )

        seat.game_joined = True
        player.playing = True
        player.waddling = False

        join_pkt = JoinTableGamePacket(seat_index=seat_index)
        update_pkt = UpdateTableGamePacket(seat_index=seat_index, nickname=player.nickname)
        await session.write(join_pkt)
        await self._broadcast_table(table, update_pkt, exclude_penguin_id=None)

        started = False
        start_messages: list[WireEncodable] = []
        # Timeline Find Four: start once two players have joined the game.
        if table.game_joined_count() > 1 and table.is_full():
            start_messages = await self._start_active_match(table)
            started = True

        return TableJoinGameResult(
            table=table,
            seat_index=seat_index,
            started=started,
            joiner_messages=[join_pkt],
            table_messages=[update_pkt],
            start_messages=start_messages,
        )

    async def get_game_state(self, session: Session) -> GameStatePacket | MatchError:
        """``z#gz`` while seated in an active table match."""
        player = session.player
        if player is None:
            return MatchError(MatchFailureKind.NOT_IN_MATCH)
        table = self.table_of(player.penguin_id)
        if table is None or table.active_match is None:
            return MatchError(MatchFailureKind.NOT_IN_MATCH)
        match = table.active_match
        if match.phase is not MatchPhase.ACTIVE:
            return MatchError(MatchFailureKind.NOT_IN_MATCH)
        room_id = player.room_id if player.room_id is not None else -1
        cached = match.state.get("_payload")
        payload: tuple[object, ...] = (
            cached if isinstance(cached, tuple) else match.rules.wire_state(match.state)
        )
        packet = GameStatePacket(room_id=room_id, state=payload)
        await session.write(packet)
        return packet

    async def apply_move(self, session: Session, move: str) -> TableMoveResult | MatchError:
        """``z#zm`` against the active table match rules."""
        player = session.player
        if player is None:
            return MatchError(MatchFailureKind.NOT_IN_MATCH)
        table = self.table_of(player.penguin_id)
        if table is None or table.active_match is None:
            return MatchError(MatchFailureKind.NOT_IN_MATCH)
        match = table.active_match
        if match.phase is not MatchPhase.ACTIVE:
            return MatchError(MatchFailureKind.WRONG_PHASE)
        seat_index = table.seat_of_penguin(player.penguin_id)
        if seat_index is None:
            return MatchError(MatchFailureKind.NOT_IN_MATCH)

        result = match.rules.apply_input(
            match.state,
            seat_index=seat_index,
            penguin_id=player.penguin_id,
            move=move,
        )
        if not result.accepted:
            return MatchError(result.reason or MatchFailureKind.INVALID_MOVE)

        match.state["_payload"] = result.state_payload
        room_id = player.room_id if player.room_id is not None else -1
        move_token = self._move_token_from_args(result.move_args, fallback=move)
        seat_token = (
            int(result.move_args[0])
            if result.move_args and isinstance(result.move_args[0], int)
            else seat_index
        )
        move_pkt = GameMovePacket(
            room_id=room_id,
            seat_index=seat_token,
            move=move_token,
        )
        messages: list[WireEncodable] = [move_pkt]
        await self._broadcast_table(table, move_pkt)
        for follow in result.follow_up_moves:
            follow_seat = (
                int(follow[0])
                if follow and isinstance(follow[0], int)
                else seat_token
            )
            follow_token = self._move_token_from_args(follow, fallback="")
            if follow_token == "":
                continue
            follow_pkt = GameMovePacket(
                room_id=room_id,
                seat_index=follow_seat,
                move=follow_token,
            )
            messages.append(follow_pkt)
            await self._broadcast_table(table, follow_pkt)

        settled: list[MatchSettleResult] = []
        if result.finished:
            settled, settle_messages = await self._settle_and_reset(table, result.scores)
            messages.extend(settle_messages)

        return TableMoveResult(
            table=table,
            input=result,
            settled=settled,
            messages=messages,
        )

    async def leave_table(
        self,
        session: Session,
        *,
        notify: bool = True,
    ) -> TableLeaveResult | MatchError:
        player = session.player
        if player is None:
            return TableLeaveResult(
                table=None,
                seat_index=None,
                messages_to_leaver=[],
                room_messages=[],
            )

        table = self.table_of(player.penguin_id)
        if table is None:
            player.table_id = None
            return TableLeaveResult(
                table=None,
                seat_index=None,
                messages_to_leaver=[],
                room_messages=[],
            )

        seat_index = table.seat_of_penguin(player.penguin_id)
        if seat_index is None:
            player.table_id = None
            self._by_penguin.pop(player.penguin_id, None)
            return MatchError(MatchFailureKind.NOT_SEATED)

        # Mid-match leave → forfeit (Timeline ``leaveGame`` / Houdini ``cz`` + reset).
        if table.active_match is not None and table.active_match.phase is MatchPhase.ACTIVE:
            await self._forfeit_participant(table, session, seat_index)
            return TableLeaveResult(
                table=table,
                seat_index=seat_index,
                messages_to_leaver=[],
                room_messages=[],
            )

        table.seats.pop(seat_index)
        player.table_id = None
        player.playing = False
        self._by_penguin.pop(player.penguin_id, None)

        room_id = table.host_room_internal_id or (player.room_id or -1)
        leave_pkt = LeaveTablePacket(room_id=room_id)
        update_pkt = self.update_table_packet(table, room_id)
        messages_to_leaver: list[WireEncodable] = []
        room_messages: list[WireEncodable] = []
        if notify:
            await session.write(leave_pkt)
            messages_to_leaver.append(leave_pkt)
            room = self.rooms.get_by_internal(room_id)
            if room is not None:
                await self.rooms.broadcast(room, update_pkt)
                room_messages.append(update_pkt)

        return TableLeaveResult(
            table=table,
            seat_index=seat_index,
            messages_to_leaver=messages_to_leaver,
            room_messages=room_messages,
        )

    async def get_tables(self, session: Session) -> GetTablesPacket | MatchError:
        player = session.player
        if player is None:
            return MatchError(MatchFailureKind.WRONG_ROOM)
        room = self.rooms.room_of(player.penguin_id)
        if room is None:
            return MatchError(MatchFailureKind.WRONG_ROOM)

        entries = tuple(table.population_entry() for table in self.tables_in_room(room.ext_id))
        packet = GetTablesPacket(room_id=room.internal_id, entries=entries)
        await session.write(packet)
        return packet

    async def disconnect(self, session: Session) -> None:
        """Clear table seat on world disconnect (room leave path also calls leave)."""
        await self.leave_table(session, notify=True)

    async def _start_active_match(self, table: GameTable) -> list[WireEncodable]:
        definition = WaddleDefinition(
            waddle_id=table.table_id,
            room_ext_id=table.definition.room_ext_id,
            seat_count=table.definition.seat_count,
            kind=MatchKind.TABLE,
            arena_ext_id=None,
            rules_key=table.rules_key,
        )
        match = Match.from_definition(definition, rules=table.rules)
        match.host_room_internal_id = table.host_room_internal_id
        for index, seat in enumerate(table.seats):
            if index >= len(match.seats):
                break
            match.seats[index].occupant = Participant.from_session(seat.session)
            if seat.session.player is not None:
                seat.session.player.playing = True

        match.state = match.rules.initial_state(table.definition.seat_count)
        match.state["_payload"] = match.rules.wire_state(match.state)
        match.phase = MatchPhase.ACTIVE
        table.active_match = match

        start_pkt = StartTableGamePacket(game_name=table_game_wire_name(table.rules_key))
        await self._broadcast_table(table, start_pkt)
        return [start_pkt]

    async def _forfeit_participant(
        self,
        table: GameTable,
        session: Session,
        seat_index: int,
    ) -> None:
        match = table.active_match
        player = session.player
        if match is None or player is None:
            return
        result = match.rules.forfeit(
            match.state,
            seat_index=seat_index,
            penguin_id=player.penguin_id,
        )
        match.state["_payload"] = result.state_payload
        close_pkt = CloseTableGamePacket(nickname=player.nickname)
        await self._broadcast_table(table, close_pkt)
        await self._settle_and_reset(table, result.scores)

    async def _settle_and_reset(
        self,
        table: GameTable,
        seat_scores: Mapping[int, int],
    ) -> tuple[list[MatchSettleResult], list[WireEncodable]]:
        match = table.active_match
        if match is None:
            return [], []
        match.phase = MatchPhase.SETTLE

        by_index: list[Participant] = []
        for seat in match.seats:
            if seat.occupant is None:
                by_index.append(Participant(penguin_id=None, nickname="", is_npc=True))
            else:
                by_index.append(seat.occupant)

        settled = await self.settler.settle_scores(seat_scores, by_index)
        messages: list[WireEncodable] = []
        coins_by_penguin = {row.penguin_id: row.coins for row in settled}

        for seat in match.seats:
            occupant = seat.occupant
            if occupant is None or occupant.session is None or occupant.penguin_id is None:
                continue
            player = occupant.session.player
            room_id = player.room_id if player is not None and player.room_id is not None else -1
            coins = coins_by_penguin.get(occupant.penguin_id, 0)
            over = GameOverPacket(room_id=room_id, coins=coins)
            messages.append(over)
            await occupant.session.write(over)

        await self._reset_table(table)
        return settled, messages

    async def _reset_table(self, table: GameTable) -> None:
        """Clear seats + active match after settle / forfeit (stay in host room)."""
        room_id = table.host_room_internal_id or -1
        for seat in list(table.seats):
            self._by_penguin.pop(seat.penguin_id, None)
            if seat.session.player is not None:
                seat.session.player.table_id = None
                seat.session.player.playing = False
                seat.session.player.waddling = False
        table.seats.clear()
        table.active_match = None
        room = self.rooms.get_by_internal(room_id)
        if room is not None:
            await self.rooms.broadcast(room, self.update_table_packet(table, room_id))

    async def _broadcast_table(
        self,
        table: GameTable,
        packet: WireEncodable,
        *,
        exclude_penguin_id: int | None = None,
    ) -> None:
        for seat in table.seats:
            if exclude_penguin_id is not None and seat.penguin_id == exclude_penguin_id:
                continue
            await seat.session.write(packet)

    @staticmethod
    def _move_token_from_args(
        move_args: tuple[object, ...],
        *,
        fallback: str,
    ) -> str | int | tuple[object, ...]:
        extras = move_args[1:]
        if len(extras) == 0:
            return fallback
        if len(extras) == 1:
            raw = extras[0]
            if isinstance(raw, (str, int)) and not isinstance(raw, bool):
                return raw
            return fallback
        return extras


__all__ = [
    "GameTable",
    "TableDefinition",
    "TableJoinGameResult",
    "TableJoinResult",
    "TableLeaveResult",
    "TableMoveResult",
    "TableSeat",
    "TableService",
    "table_game_wire_name",
]
