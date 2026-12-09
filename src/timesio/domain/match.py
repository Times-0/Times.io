"""Match / waddle engine: lobby seats → start → active → settle → teardown."""

from __future__ import annotations

from collections.abc import Callable, Mapping, MutableMapping, Sequence
from dataclasses import dataclass, field
from typing import Protocol

from pydantic import BaseModel, ConfigDict, Field

from timesio.domain.economy import EconomyService, LedgerEntry, MemoryEconomyStore
from timesio.domain.room import RoomService
from timesio.domain.session import Session
from timesio.enums import (
    CoinLedgerReason,
    MatchDisconnectPolicy,
    MatchFailureKind,
    MatchKind,
    MatchPhase,
    MatchRulesKey,
)
from timesio.errors import MatchError, WireError
from timesio.protocol.packets import (
    CardJitsuFireGameMovePacket,
    CardJitsuWaterGameMovePacket,
    CloseTableGamePacket,
    GameMovePacket,
    GameOverPacket,
    GameStatePacket,
    JoinGamePacket,
    JoinSledGamePacket,
    JoinWaddlePacket,
    LeaveWaddlePacket,
    StartCardJitsuFireMatchPacket,
    StartCardJitsuWaterMatchPacket,
    StartTableGamePacket,
    StartWaddlePacket,
    UpdateSledGamePacket,
    UpdateWaddlePacket,
    WireEncodable,
)

# Behavior oracle: coin settle ≈ score/10 with anti-cheat cap.
DEFAULT_SCORE_COIN_DIVISOR = 10
DEFAULT_MAX_SETTLE_COINS = 10_000
VACANT_SEAT_TOKEN = "0"


class WaddleDefinition(BaseModel):
    """Immutable waddle / table mat definition at the content boundary."""

    model_config = ConfigDict(frozen=True)

    waddle_id: int
    room_ext_id: int
    seat_count: int = Field(default=2, ge=1)
    kind: MatchKind = MatchKind.WADDLE
    arena_ext_id: int | None = None
    rules_key: str = MatchRulesKey.STUB.value
    disconnect_policy: MatchDisconnectPolicy = MatchDisconnectPolicy.FORFEIT


@dataclass(slots=True)
class Participant:
    """Match participant — a live player **or** NPC/bot (Sensei-shaped)."""

    penguin_id: int | None
    nickname: str
    is_npc: bool = False
    session: Session | None = None

    @classmethod
    def from_session(cls, session: Session) -> Participant:
        player = session.player
        if player is None:
            raise RuntimeError("participant requires a bound player")
        return cls(
            penguin_id=player.penguin_id,
            nickname=player.nickname,
            is_npc=False,
            session=session,
        )

    @classmethod
    def npc(cls, *, penguin_id: int, nickname: str) -> Participant:
        return cls(penguin_id=penguin_id, nickname=nickname, is_npc=True, session=None)


@dataclass(slots=True)
class MatchSeat:
    index: int
    occupant: Participant | None = None
    game_joined: bool = False

    @property
    def occupied(self) -> bool:
        return self.occupant is not None

    def seat_token(self) -> str:
        if self.occupant is None or self.occupant.penguin_id is None:
            return VACANT_SEAT_TOKEN
        return str(self.occupant.penguin_id)


@dataclass(slots=True)
class MatchInputResult:
    """Outcome of one authoritative match input.

    ``follow_up_moves`` carries extra seat-prefixed ``z#zm`` broadcasts for the
    same input (Card-Jitsu ``power`` / ``judge`` after a completing ``pick``).
    ``broadcasts`` carries Fire / Water board ``zm`` fan-out (Fire subtoken-first;
    Water ``&``-joined command tuples).
    ``private_follow_ups`` maps seat → unicast Water ``ci`` / ``ca`` / ``cp`` / ``pf``.
    """

    accepted: bool
    finished: bool = False
    state_payload: tuple[object, ...] = ()
    move_args: tuple[object, ...] = ()
    follow_up_moves: tuple[tuple[object, ...], ...] = ()
    broadcasts: tuple[tuple[object, ...], ...] = ()
    private_follow_ups: Mapping[int, tuple[tuple[object, ...], ...]] = field(
        default_factory=dict
    )
    scores: Mapping[int, int] = field(default_factory=dict)
    reason: MatchFailureKind | None = None


class MatchRules(Protocol):
    """Pluggable game rules — real minigames land later; MVP ships a stub."""

    def initial_state(self, seat_count: int) -> MutableMapping[str, object]: ...

    def apply_input(
        self,
        state: MutableMapping[str, object],
        *,
        seat_index: int,
        penguin_id: int,
        move: str,
    ) -> MatchInputResult: ...

    def forfeit(
        self,
        state: MutableMapping[str, object],
        *,
        seat_index: int,
        penguin_id: int,
    ) -> MatchInputResult: ...

    def wire_state(self, state: Mapping[str, object]) -> tuple[object, ...]: ...


def _as_int(value: object) -> int:
    if isinstance(value, bool):
        raise TypeError("bool is not a seat/score int")
    if isinstance(value, int):
        return value
    if isinstance(value, str) and value.lstrip("+-").isdigit():
        return int(value)
    raise TypeError(f"expected int-like, got {type(value)!r}")


@dataclass
class StubMatchRules:
    """Deterministic stub: alternate turns, points 1–3, first to ``target`` wins."""

    target: int = 5
    max_points_per_move: int = 3

    def initial_state(self, seat_count: int) -> MutableMapping[str, object]:
        return {
            "scores": {i: 0 for i in range(seat_count)},
            "turn": 0,
            "finished": False,
            "winner_seat": None,
        }

    def apply_input(
        self,
        state: MutableMapping[str, object],
        *,
        seat_index: int,
        penguin_id: int,
        move: str,
    ) -> MatchInputResult:
        del penguin_id
        if bool(state.get("finished")):
            return MatchInputResult(
                accepted=False,
                reason=MatchFailureKind.WRONG_PHASE,
            )
        if _as_int(state["turn"]) != seat_index:
            return MatchInputResult(
                accepted=False,
                reason=MatchFailureKind.NOT_YOUR_TURN,
            )
        try:
            points = int(move)
        except ValueError:
            return MatchInputResult(
                accepted=False,
                reason=MatchFailureKind.INVALID_MOVE,
            )
        if points < 1 or points > self.max_points_per_move:
            return MatchInputResult(
                accepted=False,
                reason=MatchFailureKind.INVALID_MOVE,
            )

        scores_raw = state["scores"]
        if not isinstance(scores_raw, dict):
            raise TypeError("stub scores must be a dict")
        scores: dict[object, object] = scores_raw
        scores[seat_index] = _as_int(scores[seat_index]) + points
        finished = _as_int(scores[seat_index]) >= self.target
        if finished:
            state["finished"] = True
            state["winner_seat"] = seat_index
        else:
            seat_count = len(scores)
            state["turn"] = (seat_index + 1) % seat_count

        payload = self.wire_state(state)
        return MatchInputResult(
            accepted=True,
            finished=finished,
            state_payload=payload,
            move_args=(seat_index, points),
            scores={_as_int(i): _as_int(v) for i, v in scores.items()},
        )

    def forfeit(
        self,
        state: MutableMapping[str, object],
        *,
        seat_index: int,
        penguin_id: int,
    ) -> MatchInputResult:
        del penguin_id
        scores_raw = state["scores"]
        if not isinstance(scores_raw, dict):
            raise TypeError("stub scores must be a dict")
        scores: dict[object, object] = scores_raw
        state["finished"] = True
        # Opponent (or first other seat) wins; forfeiting seat scores 0.
        winner: int | None = None
        for index in scores:
            if _as_int(index) != seat_index:
                winner = _as_int(index)
                break
        state["winner_seat"] = winner
        scores[seat_index] = 0
        return MatchInputResult(
            accepted=True,
            finished=True,
            state_payload=self.wire_state(state),
            move_args=(seat_index, 0),
            scores={_as_int(i): _as_int(v) for i, v in scores.items()},
        )

    def wire_state(self, state: Mapping[str, object]) -> tuple[object, ...]:
        scores_raw = state["scores"]
        if not isinstance(scores_raw, dict):
            raise TypeError("stub scores must be a dict")
        ordered = [_as_int(scores_raw[i]) for i in sorted(scores_raw, key=_as_int)]
        turn = state["turn"]
        winner = state.get("winner_seat")
        turn_token: object = _as_int(turn) if turn is not None else -1
        winner_token: object = _as_int(winner) if winner is not None else -1
        return (turn_token, winner_token, *ordered)


_RULES_REGISTRY: dict[str, MatchRules] = {
    MatchRulesKey.STUB.value: StubMatchRules(),
}
_RULES_LOOKUP: Callable[[str], MatchRules] | None = None


def set_match_rules_lookup(lookup: Callable[[str], MatchRules] | None) -> None:
    """Install a process-level rules lookup (trusted :class:`ModuleRegistry`)."""
    global _RULES_LOOKUP
    _RULES_LOOKUP = lookup


def get_match_rules(key: str) -> MatchRules:
    """Resolve ``rules_key`` via startup registry lookup, else built-in map."""
    if _RULES_LOOKUP is not None:
        return _RULES_LOOKUP(key)
    rules = _RULES_REGISTRY.get(key)
    if rules is None:
        return StubMatchRules()
    return rules


def register_builtin_match_rules(key: str, rules: MatchRules, *, replace: bool = False) -> None:
    """Explicit startup registration into the module-level fallback map."""
    normalized = key.strip().lower()
    if not normalized:
        raise ValueError("match rules key must be non-empty")
    if normalized in _RULES_REGISTRY and not replace:
        raise ValueError(f"duplicate match rules key: {normalized!r}")
    _RULES_REGISTRY[normalized] = rules


@dataclass(slots=True)
class MatchSettleResult:
    penguin_id: int
    score: int
    coins: int
    entry: LedgerEntry | None


@dataclass
class MatchSettler:
    """Bounded coin settle from match scores (ledger write)."""

    economy: EconomyService
    divisor: int = DEFAULT_SCORE_COIN_DIVISOR
    max_coins: int = DEFAULT_MAX_SETTLE_COINS

    def coins_for_score(self, score: int) -> int:
        if score < 0:
            raise MatchError(MatchFailureKind.SCORE_REJECTED)
        coins = int(round(score / self.divisor))
        if coins > self.max_coins:
            raise MatchError(MatchFailureKind.SCORE_REJECTED)
        return coins

    async def settle_scores(
        self,
        seat_scores: Mapping[int, int],
        participants: Sequence[Participant],
    ) -> list[MatchSettleResult]:
        results: list[MatchSettleResult] = []
        for seat_index, score in seat_scores.items():
            if seat_index < 0 or seat_index >= len(participants):
                continue
            participant = participants[seat_index]
            if participant.is_npc or participant.penguin_id is None:
                continue
            coins = self.coins_for_score(int(score))
            entry: LedgerEntry | None = None
            if coins > 0:
                entry = await self.economy.credit(
                    participant.penguin_id,
                    coins,
                    reason=CoinLedgerReason.GAME_SETTLE,
                )
            results.append(
                MatchSettleResult(
                    penguin_id=participant.penguin_id,
                    score=int(score),
                    coins=coins,
                    entry=entry,
                )
            )
        return results


@dataclass
class Match:
    """One authoritative match instance (waddle lobby or active game)."""

    match_id: str
    definition: WaddleDefinition
    seats: list[MatchSeat]
    phase: MatchPhase = MatchPhase.LOBBY
    rules: MatchRules = field(default_factory=StubMatchRules)
    state: MutableMapping[str, object] = field(default_factory=dict)
    host_room_internal_id: int | None = None

    @classmethod
    def from_definition(
        cls,
        definition: WaddleDefinition,
        *,
        rules: MatchRules | None = None,
    ) -> Match:
        seats = [MatchSeat(index=i) for i in range(definition.seat_count)]
        return cls(
            match_id=f"{definition.kind.value}:{definition.waddle_id}",
            definition=definition,
            seats=seats,
            rules=rules or get_match_rules(definition.rules_key),
        )

    def is_full(self) -> bool:
        return all(seat.occupied for seat in self.seats)

    def first_open_seat(self) -> MatchSeat | None:
        for seat in self.seats:
            if not seat.occupied:
                return seat
        return None

    def seat_of_penguin(self, penguin_id: int) -> MatchSeat | None:
        for seat in self.seats:
            if seat.occupant is not None and seat.occupant.penguin_id == penguin_id:
                return seat
        return None

    def seat_tokens(self) -> tuple[str, ...]:
        return tuple(seat.seat_token() for seat in self.seats)

    def participants(self) -> list[Participant]:
        return [seat.occupant for seat in self.seats if seat.occupant is not None]


@dataclass(slots=True)
class WaddleJoinResult:
    match: Match
    seat_index: int
    started: bool
    joiner_messages: list[WireEncodable]
    room_messages: list[WireEncodable]
    start_messages: list[WireEncodable] = field(default_factory=list)


@dataclass(slots=True)
class WaddleLeaveResult:
    match: Match | None
    seat_index: int | None
    messages_to_leaver: list[WireEncodable]
    room_messages: list[WireEncodable]


@dataclass(slots=True)
class MatchMoveResult:
    match: Match
    input: MatchInputResult
    settled: list[MatchSettleResult] = field(default_factory=list)
    messages: list[WireEncodable] = field(default_factory=list)


@dataclass(slots=True)
class JoinGameResult:
    """Outcome of ``w#jx`` match entry (seat + ``jx`` ack)."""

    match: Match
    seat_index: int | None
    packet: JoinGamePacket
    seated: bool
    started: bool = False


@dataclass(slots=True)
class MatchJoinGameResult:
    """Outcome of arena ``z#jz`` (Sled readiness) after waddle ``sw``."""

    match: Match
    seat_index: int
    started: bool
    joiner_messages: list[WireEncodable]
    match_messages: list[WireEncodable] = field(default_factory=list)
    start_messages: list[WireEncodable] = field(default_factory=list)


def waddle_game_wire_name(rules_key: str) -> str:
    """Timeline ``sz`` name token for a waddle ``rules_key`` (Houdini bare ``sz`` secondary)."""
    if rules_key == MatchRulesKey.SLED.value:
        return "Sled"
    return rules_key


def _sled_roster_token(*, nickname: str, color: int, tube: int) -> str:
    """Timeline/Houdini sled ``uz`` seat token: ``nick|color|tube|nick``."""
    return f"{nickname}|{color}|{tube}|{nickname}"


def _requires_arena_join(rules_key: str) -> bool:
    """Waddle rules that stay READY after ``sw`` until every seat sends ``z#jz``."""
    return rules_key == MatchRulesKey.SLED.value


class MatchService:
    """First-class waddle/table match lifecycle (stub rules for MVP tests)."""

    def __init__(
        self,
        rooms: RoomService,
        *,
        economy: EconomyService | None = None,
        settler: MatchSettler | None = None,
        rules_lookup: Callable[[str], MatchRules] | None = None,
    ) -> None:
        self.rooms = rooms
        self.economy = economy or EconomyService(store=MemoryEconomyStore())
        self.settler = settler or MatchSettler(economy=self.economy)
        self.rules_lookup: Callable[[str], MatchRules] = rules_lookup or get_match_rules
        self._definitions: dict[int, WaddleDefinition] = {}
        self._matches: dict[int, Match] = {}  # waddle_id -> Match
        self._by_penguin: dict[int, int] = {}  # penguin_id -> waddle_id

    def bind_rooms(self, rooms: RoomService) -> None:
        """Re-bind after ``WorldEngine.hydrate_places(replace=True)``."""
        self.rooms = rooms

    def bind_rules_lookup(self, lookup: Callable[[str], MatchRules] | None) -> None:
        """Point waddle registration at a trusted module-registry lookup."""
        self.rules_lookup = lookup or get_match_rules

    def register(self, definition: WaddleDefinition) -> Match:
        self._definitions[definition.waddle_id] = definition
        match = Match.from_definition(
            definition,
            rules=self.rules_lookup(definition.rules_key),
        )
        self._matches[definition.waddle_id] = match
        return match

    def get(self, waddle_id: int) -> Match | None:
        return self._matches.get(waddle_id)

    def iter_matches(self) -> list[Match]:
        """Stable snapshot of live match instances (lobby + active)."""
        return [self._matches[key] for key in sorted(self._matches)]

    def match_of(self, penguin_id: int) -> Match | None:
        waddle_id = self._by_penguin.get(penguin_id)
        if waddle_id is None:
            return None
        return self._matches.get(waddle_id)

    def seed_default_waddles(self) -> None:
        """Town 2-seat stub waddle → match arena 900 (tests / early gateways)."""
        if 1 not in self._definitions:
            self.register(
                WaddleDefinition(
                    waddle_id=1,
                    room_ext_id=100,
                    seat_count=2,
                    kind=MatchKind.WADDLE,
                    arena_ext_id=900,
                    rules_key=MatchRulesKey.STUB.value,
                )
            )

    def seed_ski_hill_tracks(self) -> None:
        """Ski Hill sled tracks (waddle 100–103) → arena 999 with Sled rules."""
        from timesio.domain.match_rules.sled import (
            SKI_HILL_EXT_ID,
            SLED_ARENA_EXT_ID,
            SLED_TRACK_DEFS,
        )

        for waddle_id, seat_count in SLED_TRACK_DEFS:
            if waddle_id in self._definitions:
                continue
            self.register(
                WaddleDefinition(
                    waddle_id=waddle_id,
                    room_ext_id=SKI_HILL_EXT_ID,
                    seat_count=seat_count,
                    kind=MatchKind.WADDLE,
                    arena_ext_id=SLED_ARENA_EXT_ID,
                    rules_key=MatchRulesKey.SLED.value,
                )
            )

    def update_waddle_packet(self, match: Match, room_id: int) -> UpdateWaddlePacket:
        return UpdateWaddlePacket(
            room_id=room_id,
            waddle_id=match.definition.waddle_id,
            seats=match.seat_tokens(),
        )

    async def join_waddle(self, session: Session, waddle_id: int) -> WaddleJoinResult | MatchError:
        player = session.player
        if player is None:
            raise RuntimeError("join_waddle requires a bound player")

        match = self._matches.get(waddle_id)
        if match is None:
            return MatchError(MatchFailureKind.UNKNOWN_WADDLE)

        if player.playing or player.waddling or player.penguin_id in self._by_penguin:
            return MatchError(MatchFailureKind.BUSY, wire=WireError.BUSY)

        if match.phase is not MatchPhase.LOBBY:
            return MatchError(MatchFailureKind.WRONG_PHASE, wire=WireError.BUSY)

        room = self.rooms.room_of(player.penguin_id)
        if room is None:
            return MatchError(MatchFailureKind.WRONG_ROOM)
        if room.ext_id != match.definition.room_ext_id:
            return MatchError(MatchFailureKind.WRONG_ROOM)

        seat = match.first_open_seat()
        if seat is None:
            return MatchError(MatchFailureKind.SEAT_FULL, wire=WireError.FULL)

        participant = Participant.from_session(session)
        seat.occupant = participant
        player.waddling = True
        self._by_penguin[player.penguin_id] = waddle_id
        match.host_room_internal_id = room.internal_id

        join_pkt = JoinWaddlePacket(
            room_id=room.internal_id,
            waddle_id=waddle_id,
        )
        update_pkt = self.update_waddle_packet(match, room.internal_id)
        await session.write(join_pkt)
        await self.rooms.broadcast(room, update_pkt)

        started = False
        start_messages: list[WireEncodable] = []
        if match.is_full():
            start_messages = await self._start_match(match)
            started = True

        return WaddleJoinResult(
            match=match,
            seat_index=seat.index,
            started=started,
            joiner_messages=[join_pkt],
            room_messages=[update_pkt],
            start_messages=start_messages,
        )

    async def leave_waddle(
        self,
        session: Session,
        *,
        notify: bool = True,
    ) -> WaddleLeaveResult | MatchError:
        player = session.player
        if player is None:
            return WaddleLeaveResult(
                match=None,
                seat_index=None,
                messages_to_leaver=[],
                room_messages=[],
            )

        match = self.match_of(player.penguin_id)
        if match is None:
            return MatchError(MatchFailureKind.NOT_SEATED)

        if match.phase is MatchPhase.ACTIVE:
            # Active leave goes through forfeit / disconnect policy.
            await self._forfeit_participant(match, session)
            return WaddleLeaveResult(
                match=match,
                seat_index=None,
                messages_to_leaver=[],
                room_messages=[],
            )

        if match.phase not in {MatchPhase.LOBBY, MatchPhase.READY}:
            return MatchError(MatchFailureKind.WRONG_PHASE)

        seat = match.seat_of_penguin(player.penguin_id)
        if seat is None:
            return MatchError(MatchFailureKind.NOT_SEATED)

        seat_index = seat.index
        seat.occupant = None
        seat.game_joined = False
        player.waddling = False
        player.playing = False
        self._by_penguin.pop(player.penguin_id, None)

        # Arena READY leave (Sled after ``sw``): restore host Ski Hill before uw.
        arena_ext = match.definition.arena_ext_id
        current = self.rooms.room_of(player.penguin_id)
        if (
            match.phase is MatchPhase.READY
            and arena_ext is not None
            and current is not None
            and current.ext_id == arena_ext
        ):
            await self.rooms.join(session, match.definition.room_ext_id)

        host_room = self.rooms.get_by_ext(match.definition.room_ext_id)
        room_id = (
            match.host_room_internal_id
            or (host_room.internal_id if host_room is not None else None)
            or (player.room_id or -1)
        )
        leave_pkt = LeaveWaddlePacket(room_id=room_id, waddle_id=match.definition.waddle_id)
        update_pkt = self.update_waddle_packet(match, room_id)
        messages_to_leaver: list[WireEncodable] = []
        room_messages: list[WireEncodable] = []
        if notify:
            await session.write(leave_pkt)
            messages_to_leaver.append(leave_pkt)
            room = self.rooms.get_by_internal(room_id)
            if room is not None:
                await self.rooms.broadcast(room, update_pkt)
                room_messages.append(update_pkt)

        return WaddleLeaveResult(
            match=match,
            seat_index=seat_index,
            messages_to_leaver=messages_to_leaver,
            room_messages=room_messages,
        )

    async def get_waddle(self, session: Session, waddle_id: int) -> UpdateWaddlePacket | MatchError:
        match = self._matches.get(waddle_id)
        if match is None:
            return MatchError(MatchFailureKind.UNKNOWN_WADDLE)
        player = session.player
        room_id = player.room_id if player is not None and player.room_id is not None else -1
        if match.host_room_internal_id is not None:
            room_id = match.host_room_internal_id
        packet = self.update_waddle_packet(match, room_id)
        await session.write(packet)
        return packet

    async def join_game(
        self,
        session: Session,
        room_ext_id: int,
        waddle_id: int,
    ) -> JoinGameResult | MatchError:
        """``w#jx`` match entry — seat into a room waddle (or ack when already playing).

        Clean-room behavior from MIT Houdini ``w#jx`` (join room waddle by id) plus
        the classic ``jx`` ext-id ack used when a client confirms game entry.
        """
        player = session.player
        if player is None:
            raise RuntimeError("join_game requires a bound player")

        match = self._matches.get(waddle_id)
        if match is None:
            return MatchError(MatchFailureKind.UNKNOWN_WADDLE)

        definition = match.definition
        already_here = self._by_penguin.get(player.penguin_id) == waddle_id

        # Already in this match (lobby seat or active arena): ack ``jx`` only.
        if already_here and (player.waddling or player.playing or match.phase is MatchPhase.ACTIVE):
            allowed_ext = {definition.room_ext_id}
            if definition.arena_ext_id is not None:
                allowed_ext.add(definition.arena_ext_id)
            if room_ext_id not in allowed_ext:
                return MatchError(MatchFailureKind.WRONG_ROOM)
            ext_id = room_ext_id
            if (
                match.phase is MatchPhase.ACTIVE
                and definition.arena_ext_id is not None
                and player.playing
            ):
                ext_id = definition.arena_ext_id
            room_id = player.room_id if player.room_id is not None else -1
            seat = match.seat_of_penguin(player.penguin_id)
            packet = JoinGamePacket(room_id=room_id, ext_id=ext_id)
            await session.write(packet)
            return JoinGameResult(
                match=match,
                seat_index=seat.index if seat is not None else None,
                packet=packet,
                seated=False,
                started=match.phase is MatchPhase.ACTIVE,
            )

        if room_ext_id != definition.room_ext_id:
            return MatchError(MatchFailureKind.WRONG_ROOM)

        room = self.rooms.room_of(player.penguin_id)
        if room is None or room.ext_id != definition.room_ext_id:
            join_result = await self.rooms.join(session, definition.room_ext_id)
            if isinstance(join_result, WireError):
                return MatchError(MatchFailureKind.WRONG_ROOM, wire=join_result)

        seated = await self.join_waddle(session, waddle_id)
        if isinstance(seated, MatchError):
            return seated

        # Prefer arena ext after a fill-triggered start; otherwise host place.
        ext_id = definition.room_ext_id
        if seated.started and definition.arena_ext_id is not None:
            ext_id = definition.arena_ext_id
        room_id = player.room_id if player.room_id is not None else -1
        packet = JoinGamePacket(room_id=room_id, ext_id=ext_id)
        await session.write(packet)
        return JoinGameResult(
            match=seated.match,
            seat_index=seated.seat_index,
            packet=packet,
            seated=True,
            started=seated.started,
        )

    async def join_match_game(self, session: Session) -> MatchJoinGameResult | MatchError:
        """``z#jz`` — enter the active waddle game after arena ``sw`` (Sled primary).

        Clean-room: Timeline SledRacing ``joinGame`` → ``jz`` / ``uz`` / ``sz Sled``
        when every track seat is ready. Stub town waddles auto-ACTIVE on fill and
        do not use this path.
        """
        player = session.player
        if player is None:
            raise RuntimeError("join_match_game requires a bound player")

        match = self.match_of(player.penguin_id)
        if match is None:
            return MatchError(MatchFailureKind.NOT_SEATED)
        if not _requires_arena_join(match.definition.rules_key):
            return MatchError(MatchFailureKind.WRONG_PHASE)
        if match.phase is MatchPhase.ACTIVE:
            return MatchError(MatchFailureKind.WRONG_PHASE, wire=WireError.BUSY)
        if match.phase is not MatchPhase.READY:
            return MatchError(MatchFailureKind.WRONG_PHASE)

        seat = match.seat_of_penguin(player.penguin_id)
        if seat is None:
            return MatchError(MatchFailureKind.NOT_SEATED)

        tube = int(player.hand)
        if seat.game_joined:
            join_pkt = JoinSledGamePacket(
                seat_index=seat.index,
                nickname=player.nickname,
                color=int(player.color),
                tube=tube,
            )
            await session.write(join_pkt)
            return MatchJoinGameResult(
                match=match,
                seat_index=seat.index,
                started=False,
                joiner_messages=[join_pkt],
            )

        seat.game_joined = True
        player.playing = True
        player.waddling = False

        join_pkt = JoinSledGamePacket(
            seat_index=seat.index,
            nickname=player.nickname,
            color=int(player.color),
            tube=tube,
        )
        roster = self._sled_roster(match)
        update_pkt = UpdateSledGamePacket(players=roster)
        await session.write(join_pkt)
        await self._broadcast_match(match, update_pkt)

        started = False
        start_messages: list[WireEncodable] = []
        if self._arena_ready_count(match) >= match.definition.seat_count:
            start_messages = await self._activate_arena_match(match)
            started = True

        return MatchJoinGameResult(
            match=match,
            seat_index=seat.index,
            started=started,
            joiner_messages=[join_pkt],
            match_messages=[update_pkt],
            start_messages=start_messages,
        )

    async def get_game_state(self, session: Session) -> GameStatePacket | MatchError:
        player = session.player
        if player is None:
            return MatchError(MatchFailureKind.NOT_IN_MATCH)
        match = self.match_of(player.penguin_id)
        if match is None:
            return MatchError(MatchFailureKind.NOT_IN_MATCH)
        if match.phase not in {MatchPhase.READY, MatchPhase.ACTIVE}:
            return MatchError(MatchFailureKind.NOT_IN_MATCH)
        room_id = player.room_id if player.room_id is not None else -1
        if match.phase is MatchPhase.READY and _requires_arena_join(match.definition.rules_key):
            # Timeline Sled ``gz``: ``seat_count%joined`` while waiting on ``jz``.
            payload: tuple[object, ...] = (
                match.definition.seat_count,
                self._arena_ready_count(match),
            )
        elif match.definition.rules_key == MatchRulesKey.CARD_JITSU_FIRE.value:
            # Fire ``gz`` is seat-private (deck) — rebuild from rules, ignore cache.
            from timesio.domain.extensions import unwrap_match_rules

            seat = match.seat_of_penguin(player.penguin_id)
            seat_index = seat.index if seat is not None else 0
            fire_rules = unwrap_match_rules(match.rules)
            wire_for_seat = getattr(fire_rules, "wire_state_for_seat", None)
            if callable(wire_for_seat):
                payload = tuple(wire_for_seat(match.state, seat_index))
            else:
                payload = fire_rules.wire_state(match.state)
        else:
            cached = match.state.get("_payload")
            payload = (
                cached if isinstance(cached, tuple) else match.rules.wire_state(match.state)
            )
        packet = GameStatePacket(room_id=room_id, state=payload)
        await session.write(packet)
        return packet

    async def claim_finish(self, session: Session) -> MatchMoveResult | MatchError:
        """Inbound ``z#zo`` finish claim for Sled (Timeline + Houdini payout path)."""
        player = session.player
        if player is None:
            return MatchError(MatchFailureKind.NOT_IN_MATCH)
        match = self.match_of(player.penguin_id)
        if match is None or match.phase is not MatchPhase.ACTIVE:
            return MatchError(MatchFailureKind.WRONG_PHASE)
        if match.definition.rules_key != MatchRulesKey.SLED.value:
            return MatchError(MatchFailureKind.WRONG_PHASE)
        return await self.apply_move(session, "finish")

    async def apply_move(self, session: Session, move: str) -> MatchMoveResult | MatchError:
        player = session.player
        if player is None:
            return MatchError(MatchFailureKind.NOT_IN_MATCH)
        match = self.match_of(player.penguin_id)
        if match is None or match.phase is not MatchPhase.ACTIVE:
            return MatchError(MatchFailureKind.WRONG_PHASE)
        seat = match.seat_of_penguin(player.penguin_id)
        if seat is None:
            return MatchError(MatchFailureKind.NOT_IN_MATCH)

        # Fire Sensei mats seat an NPC — mark board mode before first input.
        if (
            match.definition.rules_key == MatchRulesKey.CARD_JITSU_FIRE.value
            and "sensei" not in match.state
        ):
            match.state["sensei"] = any(
                s.occupant is not None and s.occupant.is_npc for s in match.seats
            )

        result = match.rules.apply_input(
            match.state,
            seat_index=seat.index,
            penguin_id=player.penguin_id,
            move=move,
        )
        if not result.accepted:
            return MatchError(result.reason or MatchFailureKind.INVALID_MOVE)

        match.state["_payload"] = result.state_payload
        room_id = player.room_id if player.room_id is not None else -1
        messages: list[WireEncodable] = []
        rules_key = match.definition.rules_key

        if rules_key == MatchRulesKey.CARD_JITSU_FIRE.value and result.broadcasts:
            for event in result.broadcasts:
                if not event:
                    continue
                fire_pkt = CardJitsuFireGameMovePacket(
                    subtoken=str(event[0]),
                    args=tuple(event[1:]),
                )
                messages.append(fire_pkt)
                await self._broadcast_match(match, fire_pkt)
        elif rules_key == MatchRulesKey.CARD_JITSU_WATER.value:
            messages.extend(
                await self._emit_water_move_packets(
                    match,
                    room_id=room_id,
                    result=result,
                )
            )
        else:
            if result.move_args:
                seat_token = _as_int(result.move_args[0])
                extras = result.move_args[1:]
                move_token: str | int | tuple[object, ...]
                if len(extras) == 0:
                    move_token = move
                elif len(extras) == 1:
                    raw_move = extras[0]
                    if isinstance(raw_move, (str, int)) and not isinstance(raw_move, bool):
                        move_token = raw_move
                    else:
                        move_token = move
                else:
                    move_token = extras
            else:
                seat_token = seat.index
                move_token = move
            move_pkt = GameMovePacket(
                room_id=room_id,
                seat_index=seat_token,
                move=move_token,
            )
            messages.append(move_pkt)
            await self._broadcast_match(match, move_pkt)
            for follow in result.follow_up_moves:
                follow_seat = (
                    _as_int(follow[0])
                    if follow and isinstance(follow[0], int)
                    else seat_token
                )
                follow_extras = follow[1:] if follow else ()
                if len(follow_extras) == 0:
                    continue
                if len(follow_extras) == 1:
                    raw_follow = follow_extras[0]
                    follow_move: str | int | tuple[object, ...]
                    if isinstance(raw_follow, (str, int)) and not isinstance(
                        raw_follow, bool
                    ):
                        follow_move = raw_follow
                    else:
                        continue
                else:
                    follow_move = follow_extras
                follow_pkt = GameMovePacket(
                    room_id=room_id,
                    seat_index=follow_seat,
                    move=follow_move,
                )
                messages.append(follow_pkt)
                await self._broadcast_match(match, follow_pkt)

        settled: list[MatchSettleResult] = []
        if result.finished:
            settled, settle_messages = await self._settle_and_teardown(match, result.scores)
            messages.extend(settle_messages)

        return MatchMoveResult(
            match=match,
            input=result,
            settled=settled,
            messages=messages,
        )

    async def disconnect(self, session: Session) -> None:
        """Leave lobby seat or forfeit active match; part of world disconnect path."""
        player = session.player
        if player is None:
            return
        match = self.match_of(player.penguin_id)
        if match is None:
            player.waddling = False
            player.playing = False
            return

        if match.phase in {MatchPhase.LOBBY, MatchPhase.READY}:
            await self.leave_waddle(session, notify=True)
            return

        if match.phase is MatchPhase.ACTIVE:
            policy = match.definition.disconnect_policy
            if policy is MatchDisconnectPolicy.FORFEIT:
                await self._forfeit_participant(match, session)
            else:
                await self.leave_waddle(session, notify=True)
            return

        self._clear_participant(match, player.penguin_id)

    async def _start_match(self, match: Match) -> list[WireEncodable]:
        match.phase = MatchPhase.READY
        messages: list[WireEncodable] = []
        arena_join = _requires_arena_join(match.definition.rules_key)

        for seat in match.seats:
            seat.game_joined = False
            occupant = seat.occupant
            if occupant is None or occupant.session is None or occupant.session.player is None:
                continue
            occupant.session.player.waddling = False
            if arena_join:
                occupant.session.player.playing = False

        arena_ext = match.definition.arena_ext_id
        if arena_ext is not None:
            for seat in match.seats:
                occupant = seat.occupant
                if occupant is None or occupant.session is None:
                    continue
                join_result = await self.rooms.join(
                    occupant.session,
                    arena_ext,
                    allow_match_arena=True,
                )
                if isinstance(join_result, WireError):
                    # Roll back to lobby on arena failure.
                    match.phase = MatchPhase.LOBBY
                    raise MatchError(MatchFailureKind.WRONG_ROOM, wire=join_result)

        # Timeline Sled ``sw``: arena ext_id, waddle id, seat capacity.
        sw_room_id = arena_ext if arena_ext is not None else (match.host_room_internal_id or -1)
        start_pkt = StartWaddlePacket(
            room_id=sw_room_id,
            waddle_id=match.definition.waddle_id,
            seat_count=match.definition.seat_count if arena_join else None,
        )
        messages.append(start_pkt)

        fire_pkt: StartCardJitsuFireMatchPacket | None = None
        if match.definition.rules_key == MatchRulesKey.CARD_JITSU_FIRE.value:
            fire_pkt = self._fire_match_start_packet(match)
            messages.append(fire_pkt)

        water_pkt: StartCardJitsuWaterMatchPacket | None = None
        if match.definition.rules_key == MatchRulesKey.CARD_JITSU_WATER.value:
            water_pkt = self._water_match_start_packet(match)
            messages.append(water_pkt)

        for seat in match.seats:
            occupant = seat.occupant
            if occupant is None or occupant.session is None:
                continue
            await occupant.session.write(start_pkt)
            if fire_pkt is not None:
                await occupant.session.write(fire_pkt)
            if water_pkt is not None:
                await occupant.session.write(water_pkt)

        if arena_join:
            # Stay READY until every seat sends ``z#jz`` → ``sz Sled``.
            match.state = {
                "seat_count": match.definition.seat_count,
                "ready": 0,
            }
            match.state["_payload"] = (
                match.definition.seat_count,
                0,
            )
            return messages

        match.state = match.rules.initial_state(match.definition.seat_count)
        if match.definition.rules_key == MatchRulesKey.CARD_JITSU_FIRE.value:
            sensei_seat: int | None = None
            for seat in match.seats:
                if seat.occupant is not None and seat.occupant.is_npc:
                    sensei_seat = seat.index
                    break
            match.state["sensei"] = sensei_seat is not None
            match.state["sensei_seat"] = sensei_seat
        match.state["_payload"] = match.rules.wire_state(match.state)
        match.phase = MatchPhase.ACTIVE

        for seat in match.seats:
            occupant = seat.occupant
            if occupant is None or occupant.session is None or occupant.session.player is None:
                continue
            occupant.session.player.playing = True

        if match.definition.rules_key == MatchRulesKey.CARD_JITSU_WATER.value:
            messages.extend(await self._bootstrap_water_board(match))

        return messages

    async def _activate_arena_match(self, match: Match) -> list[WireEncodable]:
        """Emit ``sz`` and flip READY → ACTIVE once every arena seat has joined."""
        match.state = match.rules.initial_state(match.definition.seat_count)
        match.state["_payload"] = match.rules.wire_state(match.state)
        match.phase = MatchPhase.ACTIVE
        start_pkt = StartTableGamePacket(
            game_name=waddle_game_wire_name(match.definition.rules_key)
        )
        await self._broadcast_match(match, start_pkt)
        return [start_pkt]

    def _arena_ready_count(self, match: Match) -> int:
        return sum(1 for seat in match.seats if seat.game_joined and seat.occupied)

    def _sled_roster(self, match: Match) -> tuple[str, ...]:
        tokens: list[str] = []
        for seat in match.seats:
            if not seat.game_joined or seat.occupant is None:
                continue
            player = (
                seat.occupant.session.player
                if seat.occupant.session is not None
                else None
            )
            nickname = seat.occupant.nickname
            color = int(player.color) if player is not None else 1
            tube = int(player.hand) if player is not None else 0
            tokens.append(_sled_roster_token(nickname=nickname, color=color, tube=tube))
        return tuple(tokens)

    def _fire_match_start_packet(self, match: Match) -> StartCardJitsuFireMatchPacket:
        """Timeline-shaped ``cjms`` roster for Card-Jitsu Fire mat fill."""
        from timesio.domain.match_rules.card_jitsu_fire import CARD_JITSU_FIRE_ARENA_EXT_ID

        colors, belts, penguin_ids = self._elemental_cjms_roster(match)
        arena = match.definition.arena_ext_id or CARD_JITSU_FIRE_ARENA_EXT_ID
        return StartCardJitsuFireMatchPacket(
            waddle_id=match.definition.waddle_id,
            arena_ext_id=arena,
            stamp_room_ext_id=-arena,
            mode=2,
            colors=colors,
            belts=belts,
            penguin_ids=penguin_ids,
        )

    def _water_match_start_packet(self, match: Match) -> StartCardJitsuWaterMatchPacket:
        """Timeline-shaped ``cjms`` roster for Card-Jitsu Water mat fill."""
        from timesio.domain.match_rules.card_jitsu_water import CARD_JITSU_WATER_ARENA_EXT_ID

        colors, belts, penguin_ids = self._elemental_cjms_roster(match)
        arena = match.definition.arena_ext_id or CARD_JITSU_WATER_ARENA_EXT_ID
        return StartCardJitsuWaterMatchPacket(
            waddle_id=match.definition.waddle_id,
            arena_ext_id=arena,
            stamp_room_ext_id=-arena,
            mode=2,
            colors=colors,
            belts=belts,
            penguin_ids=penguin_ids,
        )

    async def _bootstrap_water_board(self, match: Match) -> list[WireEncodable]:
        """Emit Water ``bi`` / ``bv`` / ``cv`` + per-seat ``po`` / ``ci`` at ACTIVE."""
        from timesio.domain.extensions import unwrap_match_rules

        rules = unwrap_match_rules(match.rules)
        broadcasts = getattr(rules, "bootstrap_broadcasts", None)
        unicasts = getattr(rules, "bootstrap_unicasts", None)
        if not callable(broadcasts) or not callable(unicasts):
            return []
        messages: list[WireEncodable] = []
        for tokens in broadcasts(match.state):
            if not isinstance(tokens, tuple) or not tokens:
                continue
            pkt = CardJitsuWaterGameMovePacket(tokens=tokens)
            messages.append(pkt)
            await self._broadcast_match(match, pkt)
        private = unicasts(match.state)
        if isinstance(private, Mapping):
            for seat_index, token_lists in private.items():
                index = _as_int(seat_index)
                seat = match.seats[index] if 0 <= index < len(match.seats) else None
                if seat is None or seat.occupant is None or seat.occupant.session is None:
                    continue
                if not isinstance(token_lists, tuple):
                    continue
                for tokens in token_lists:
                    if not isinstance(tokens, tuple) or not tokens:
                        continue
                    pkt = CardJitsuWaterGameMovePacket(tokens=tokens)
                    messages.append(pkt)
                    await seat.occupant.session.write(pkt)
        return messages

    async def _emit_water_move_packets(
        self,
        match: Match,
        *,
        room_id: int,
        result: MatchInputResult,
    ) -> list[WireEncodable]:
        """Broadcast / unicast Water ``&``-joined ``zm`` bodies via ``broadcasts``.

        Prefers ``MatchInputResult.broadcasts`` (Fire coexistence). Falls back to
        ``move_args`` / ``follow_up_moves`` for older call shapes.
        """
        del room_id
        messages: list[WireEncodable] = []
        public: list[tuple[object, ...]] = []
        if result.broadcasts:
            public.extend(result.broadcasts)
        else:
            if result.move_args:
                public.append(result.move_args)
            public.extend(result.follow_up_moves)
        for tokens in public:
            if not tokens:
                continue
            pkt = CardJitsuWaterGameMovePacket(tokens=tokens)
            messages.append(pkt)
            await self._broadcast_match(match, pkt)
        for seat_index, token_lists in result.private_follow_ups.items():
            seat = (
                match.seats[seat_index]
                if 0 <= seat_index < len(match.seats)
                else None
            )
            if seat is None or seat.occupant is None or seat.occupant.session is None:
                continue
            for tokens in token_lists:
                if not tokens:
                    continue
                pkt = CardJitsuWaterGameMovePacket(tokens=tokens)
                messages.append(pkt)
                await seat.occupant.session.write(pkt)
        return messages

    def _elemental_cjms_roster(
        self,
        match: Match,
    ) -> tuple[tuple[int, ...], tuple[int, ...], tuple[int, ...]]:
        """Shared Fire/Water ``cjms`` roster: colors, belts, penguin ids."""
        colors: list[int] = []
        belts: list[int] = []
        penguin_ids: list[int] = []
        for seat in match.seats:
            occupant = seat.occupant
            if occupant is None:
                colors.append(0)
                belts.append(0)
                penguin_ids.append(0)
                continue
            color = 0
            belt = 0
            if occupant.session is not None and occupant.session.player is not None:
                color = int(occupant.session.player.color)
                belt = int(occupant.session.player.ninja_rank)
            penguin_ids.append(int(occupant.penguin_id) if occupant.penguin_id is not None else 0)
            colors.append(color)
            belts.append(belt)
        return tuple(colors), tuple(belts), tuple(penguin_ids)

    async def _forfeit_participant(self, match: Match, session: Session) -> None:
        player = session.player
        if player is None:
            return
        seat = match.seat_of_penguin(player.penguin_id)
        if seat is None:
            return
        result = match.rules.forfeit(
            match.state,
            seat_index=seat.index,
            penguin_id=player.penguin_id,
        )
        match.state["_payload"] = result.state_payload
        close_pkt = CloseTableGamePacket(nickname=player.nickname)
        await self._broadcast_match(match, close_pkt)
        await self._settle_and_teardown(match, result.scores)

    async def _settle_and_teardown(
        self,
        match: Match,
        seat_scores: Mapping[int, int],
    ) -> tuple[list[MatchSettleResult], list[WireEncodable]]:
        match.phase = MatchPhase.SETTLE
        # Map seat index → participant including empty gaps for settler indexing.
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

        await self._teardown(match)
        return settled, messages

    async def _teardown(self, match: Match) -> None:
        match.phase = MatchPhase.TEARDOWN
        host_ext = match.definition.room_ext_id
        for seat in match.seats:
            occupant = seat.occupant
            if occupant is None:
                continue
            if occupant.penguin_id is not None:
                self._by_penguin.pop(occupant.penguin_id, None)
            if occupant.session is not None and occupant.session.player is not None:
                player = occupant.session.player
                player.playing = False
                player.waddling = False
                # Restore to host place when still in a match arena.
                current = self.rooms.room_of(player.penguin_id)
                if (
                    current is not None
                    and match.definition.arena_ext_id is not None
                    and current.ext_id == match.definition.arena_ext_id
                ):
                    await self.rooms.join(occupant.session, host_ext)
            seat.occupant = None

        # Reset lobby for the next fill.
        fresh = Match.from_definition(match.definition, rules=match.rules)
        fresh.host_room_internal_id = match.host_room_internal_id
        self._matches[match.definition.waddle_id] = fresh

    def _clear_participant(self, match: Match, penguin_id: int) -> None:
        seat = match.seat_of_penguin(penguin_id)
        if seat is not None and seat.occupant is not None:
            if seat.occupant.session is not None and seat.occupant.session.player is not None:
                seat.occupant.session.player.waddling = False
                seat.occupant.session.player.playing = False
            seat.occupant = None
        self._by_penguin.pop(penguin_id, None)

    async def _broadcast_match(self, match: Match, packet: WireEncodable) -> None:
        for seat in match.seats:
            occupant = seat.occupant
            if occupant is None or occupant.session is None:
                continue
            await occupant.session.write(packet)

    def seat_npc(self, waddle_id: int, *, penguin_id: int, nickname: str) -> MatchSeat:
        """Test / Sensei helper: seat an NPC without a Session."""
        match = self._matches.get(waddle_id)
        if match is None:
            raise MatchError(MatchFailureKind.UNKNOWN_WADDLE)
        seat = match.first_open_seat()
        if seat is None:
            raise MatchError(MatchFailureKind.SEAT_FULL, wire=WireError.FULL)
        seat.occupant = Participant.npc(penguin_id=penguin_id, nickname=nickname)
        if penguin_id is not None:
            self._by_penguin[penguin_id] = waddle_id
        return seat
