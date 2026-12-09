"""Solo mini-game session spine: enter arcade → score settle → leave.

Clean-room wire (not Timeline GPL):
- Club Penguin Protocol wiki ``j#jg`` (Join Game)
- MIT Houdini ``XTPacket('zo', ext='z')`` game-over score settle
- Leave via ``z#lz`` (project behavior inventory leave-game token) restoring
  the previous place room

Per-title engines bind via ``MiniGameDefinition.rules_key`` (Bean Counters,
Puffle Round-Up, Hydro-Hopper, Ice Fishing, Cart Surfer, Thin Ice, Jet Pack,
Pizzatron, Catchin' Waves, Aqua Grabber, Paint By Letters books 917–919, …).
Remaining arcade titles stay on the shared stub score path until scheduled under
deferred-pipeline 6b.

Astro Barrier (CP room 900) is intentionally omitted: stub match arena owns
``ext_id`` 900 as ``RoomKind.MATCH_ARENA``. Registering a solo
``MiniGameDefinition`` on 900 would bind ``j#jg``/``z#zo``/``z#lz`` onto that
same place without remapping the arena — defer until the arena moves off 900.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field

from timesio.domain.economy import EconomyService, LedgerEntry, MemoryEconomyStore
from timesio.domain.match import DEFAULT_MAX_SETTLE_COINS, DEFAULT_SCORE_COIN_DIVISOR
from timesio.domain.room import JoinResult, RoomDefinition, RoomService
from timesio.domain.session import Session
from timesio.domain.stamp import StampService
from timesio.enums import (
    CoinLedgerReason,
    MatchFailureKind,
    MatchPhase,
    RoomKind,
    SoloGameRulesKey,
)
from timesio.errors import MatchError, WireError
from timesio.protocol.packets import GameOverPacket, WireEncodable


class ScoreCreditMode(StrEnum):
    """How client score maps to coins (Houdini ``default_score_games`` split)."""

    RAW_SCORE = "raw_score"
    DIVIDE_BY_TEN = "divide_by_ten"


class MiniGameDefinition(BaseModel):
    """Immutable arcade title bound to a catalog ``ext_id``."""

    model_config = ConfigDict(frozen=True)

    key: str = Field(min_length=1)
    name: str = Field(min_length=1)
    room_ext_id: int = Field(ge=1)
    score_mode: ScoreCreditMode = ScoreCreditMode.DIVIDE_BY_TEN
    max_coins: int = Field(default=DEFAULT_MAX_SETTLE_COINS, ge=0)
    rules_key: str | None = None
    stamp_ids: tuple[int, ...] = ()


@dataclass(slots=True)
class MiniGameSession:
    """One penguin's active solo arcade session."""

    penguin_id: int
    definition: MiniGameDefinition
    phase: MatchPhase = MatchPhase.ACTIVE
    return_ext_id: int | None = None


@dataclass(slots=True)
class MiniGameEnterResult:
    session: MiniGameSession
    join: JoinResult


@dataclass(slots=True)
class MiniGameScoreResult:
    session: MiniGameSession
    score: int
    coins: int
    entry: LedgerEntry | None
    packet: GameOverPacket


@dataclass(slots=True)
class MiniGameLeaveResult:
    session: MiniGameSession | None
    join: JoinResult | None = None
    messages: list[WireEncodable] = field(default_factory=list)


class GameSessionService:
    """Shared enter / score / leave façade for stubbed solo mini-games."""

    def __init__(
        self,
        rooms: RoomService,
        *,
        economy: EconomyService | None = None,
        stamps: StampService | None = None,
        definitions: Sequence[MiniGameDefinition] | None = None,
        seed_builtin: bool = True,
    ) -> None:
        self.rooms = rooms
        self.economy = economy or EconomyService(store=MemoryEconomyStore())
        self.stamps = stamps
        self._definitions: dict[int, MiniGameDefinition] = {}
        self._by_penguin: dict[int, MiniGameSession] = {}
        if definitions is not None:
            for definition in definitions:
                self.register(definition)
        elif seed_builtin:
            self.seed_default_games()

    def bind_rooms(self, rooms: RoomService) -> None:
        """Re-bind after ``WorldEngine.hydrate_places(replace=True)``."""
        self.rooms = rooms

    def bind_economy(self, economy: EconomyService) -> None:
        self.economy = economy

    def bind_stamps(self, stamps: StampService | None) -> None:
        self.stamps = stamps

    def register(self, definition: MiniGameDefinition) -> MiniGameDefinition:
        self._definitions[definition.room_ext_id] = definition
        if self.rooms.get_by_ext(definition.room_ext_id) is None:
            self.rooms.register(
                RoomDefinition(
                    internal_id=definition.room_ext_id,
                    ext_id=definition.room_ext_id,
                    name=definition.key,
                    kind=RoomKind.ARCADE,
                    max_users=80,
                )
            )
        return definition

    def seed_default_games(self) -> None:
        """Register builtin arcade stubs (solo score titles through Dance Contest)."""
        from timesio.domain.games import BUILTIN_MINI_GAMES

        for definition in BUILTIN_MINI_GAMES:
            if definition.room_ext_id not in self._definitions:
                self.register(definition)

    def get(self, room_ext_id: int) -> MiniGameDefinition | None:
        return self._definitions.get(room_ext_id)

    def session_of(self, penguin_id: int) -> MiniGameSession | None:
        return self._by_penguin.get(penguin_id)

    def definitions(self) -> Mapping[int, MiniGameDefinition]:
        return dict(self._definitions)

    def coins_for_score(self, definition: MiniGameDefinition, score: int) -> int:
        if score < 0:
            raise MatchError(MatchFailureKind.SCORE_REJECTED)
        if definition.score_mode is ScoreCreditMode.RAW_SCORE:
            coins = int(score)
        else:
            coins = int(round(score / DEFAULT_SCORE_COIN_DIVISOR))
        if coins > definition.max_coins:
            raise MatchError(MatchFailureKind.SCORE_REJECTED)
        return coins

    async def enter(
        self,
        session: Session,
        room_ext_id: int,
    ) -> MiniGameEnterResult | MatchError:
        player = session.player
        if player is None:
            raise RuntimeError("enter requires a bound player")
        definition = self._definitions.get(room_ext_id)
        if definition is None:
            return MatchError(MatchFailureKind.WRONG_ROOM, wire=WireError.WRONG_TYPE)
        existing = self._by_penguin.get(player.penguin_id)
        if player.waddling or (player.playing and existing is None):
            return MatchError(MatchFailureKind.BUSY, wire=WireError.BUSY)

        current = self.rooms.room_of(player.penguin_id)
        return_ext: int | None = None
        if current is not None and current.kind is not RoomKind.ARCADE:
            return_ext = current.ext_id
        elif player.previous_room_internal_id is not None:
            previous = self.rooms.get_by_internal(player.previous_room_internal_id)
            if previous is not None and previous.kind is not RoomKind.ARCADE:
                return_ext = previous.ext_id

        # Clear prior solo session without restoring rooms when re-entering.
        if existing is not None:
            self._by_penguin.pop(player.penguin_id, None)
            player.playing = False

        join = await self.rooms.join(session, room_ext_id)
        if isinstance(join, WireError):
            return MatchError(MatchFailureKind.WRONG_ROOM, wire=join)

        player.playing = True
        game_session = MiniGameSession(
            penguin_id=player.penguin_id,
            definition=definition,
            phase=MatchPhase.ACTIVE,
            return_ext_id=return_ext,
        )
        self._by_penguin[player.penguin_id] = game_session
        return MiniGameEnterResult(session=game_session, join=join)

    async def score(
        self,
        session: Session,
        score: int,
    ) -> MiniGameScoreResult | MatchError:
        player = session.player
        if player is None:
            raise RuntimeError("score requires a bound player")
        game = self._by_penguin.get(player.penguin_id)
        if game is None:
            return MatchError(MatchFailureKind.NOT_IN_MATCH)
        if game.phase is not MatchPhase.ACTIVE:
            return MatchError(MatchFailureKind.WRONG_PHASE)

        room = self.rooms.room_of(player.penguin_id)
        if room is None or room.ext_id != game.definition.room_ext_id:
            return MatchError(MatchFailureKind.WRONG_ROOM, wire=WireError.WRONG_TYPE)

        stamp_fields: tuple[str, int, int, int] | None = None
        try:
            if game.definition.rules_key == SoloGameRulesKey.BEAN_COUNTERS.value:
                coins, stamp_fields = await self._bean_counters_settle(
                    player.penguin_id,
                    score,
                    stamp_ids=game.definition.stamp_ids,
                )
            elif game.definition.rules_key == SoloGameRulesKey.PUFFLE_ROUNDUP.value:
                coins, stamp_fields = await self._puffle_roundup_settle(
                    player.penguin_id,
                    score,
                    stamp_ids=game.definition.stamp_ids,
                )
            elif game.definition.rules_key == SoloGameRulesKey.HYDRO_HOPPER.value:
                coins, stamp_fields = await self._hydro_hopper_settle(
                    player.penguin_id,
                    score,
                    stamp_ids=game.definition.stamp_ids,
                )
            elif game.definition.rules_key == SoloGameRulesKey.ICE_FISHING.value:
                coins, stamp_fields = await self._ice_fishing_settle(
                    player.penguin_id,
                    score,
                    stamp_ids=game.definition.stamp_ids,
                )
            elif game.definition.rules_key == SoloGameRulesKey.CART_SURFER.value:
                coins, stamp_fields = await self._cart_surfer_settle(
                    player.penguin_id,
                    score,
                    stamp_ids=game.definition.stamp_ids,
                )
            elif game.definition.rules_key == SoloGameRulesKey.JET_PACK.value:
                coins, stamp_fields = await self._jet_pack_settle(
                    player.penguin_id,
                    score,
                    stamp_ids=game.definition.stamp_ids,
                )
            elif game.definition.rules_key == SoloGameRulesKey.THIN_ICE.value:
                coins, stamp_fields = await self._thin_ice_settle(
                    player.penguin_id,
                    score,
                    stamp_ids=game.definition.stamp_ids,
                )
            elif game.definition.rules_key == SoloGameRulesKey.PIZZATRON.value:
                coins, stamp_fields = await self._pizzatron_settle(
                    player.penguin_id,
                    score,
                    stamp_ids=game.definition.stamp_ids,
                )
            elif game.definition.rules_key == SoloGameRulesKey.CATCHIN_WAVES.value:
                coins, stamp_fields = await self._catchin_waves_settle(
                    player.penguin_id,
                    score,
                    stamp_ids=game.definition.stamp_ids,
                )
            elif game.definition.rules_key == SoloGameRulesKey.AQUA_GRABBER.value:
                coins, stamp_fields = await self._aqua_grabber_settle(
                    player.penguin_id,
                    score,
                    stamp_ids=game.definition.stamp_ids,
                )
            elif game.definition.rules_key == SoloGameRulesKey.PAINT_BY_LETTERS.value:
                coins, stamp_fields = await self._paint_by_letters_settle(
                    player.penguin_id,
                    score,
                    room_ext_id=game.definition.room_ext_id,
                    stamp_ids=game.definition.stamp_ids,
                )
            else:
                coins = self.coins_for_score(game.definition, score)
        except MatchError as exc:
            return exc

        game.phase = MatchPhase.SETTLE
        entry: LedgerEntry | None = None
        if coins > 0:
            entry = await self.economy.credit(
                player.penguin_id,
                coins,
                reason=CoinLedgerReason.GAME_SETTLE,
            )

        room_id = player.room_id if player.room_id is not None else -1
        if stamp_fields is None:
            packet = GameOverPacket(room_id=room_id, coins=coins)
        else:
            recent, collected, group_total, owned_all = stamp_fields
            packet = GameOverPacket(
                room_id=room_id,
                coins=coins,
                recent_stamp_ids=recent,
                stamps_collected=collected,
                stamps_total=group_total,
                total_stamps=owned_all,
            )
        await session.write(packet)
        # End-screen stays in arcade until leave / room transfer.
        game.phase = MatchPhase.ACTIVE
        return MiniGameScoreResult(
            session=game,
            score=score,
            coins=coins,
            entry=entry,
            packet=packet,
        )

    async def _bean_counters_settle(
        self,
        penguin_id: int,
        score: int,
        *,
        stamp_ids: tuple[int, ...],
    ) -> tuple[int, tuple[str, int, int, int]]:
        from timesio.domain.games.bean_counters import BeanCountersRules

        rules = BeanCountersRules(stamp_ids=stamp_ids)
        owned: list[int] = []
        recent: list[int] = []
        if self.stamps is not None:
            earned = await self.stamps.list_earned(penguin_id)
            owned = [row.stamp_id for row in earned]
            recent = [row.stamp_id for row in earned if row.is_recent]
        settle = rules.settle(
            score,
            owned_stamp_ids=owned,
            recent_stamp_ids=recent,
            total_stamps=len(owned),
        )
        return settle.coins, settle.stamp_info.as_parts()

    async def _puffle_roundup_settle(
        self,
        penguin_id: int,
        score: int,
        *,
        stamp_ids: tuple[int, ...],
    ) -> tuple[int, tuple[str, int, int, int]]:
        from timesio.domain.games.puffle_roundup import PuffleRoundUpRules

        rules = PuffleRoundUpRules(stamp_ids=stamp_ids)
        owned: list[int] = []
        recent: list[int] = []
        if self.stamps is not None:
            earned = await self.stamps.list_earned(penguin_id)
            owned = [row.stamp_id for row in earned]
            recent = [row.stamp_id for row in earned if row.is_recent]
        settle = rules.settle(
            score,
            owned_stamp_ids=owned,
            recent_stamp_ids=recent,
            total_stamps=len(owned),
        )
        return settle.coins, settle.stamp_info.as_parts()

    async def _hydro_hopper_settle(
        self,
        penguin_id: int,
        score: int,
        *,
        stamp_ids: tuple[int, ...],
    ) -> tuple[int, tuple[str, int, int, int]]:
        from timesio.domain.games.hydro_hopper import HydroHopperRules

        rules = HydroHopperRules(stamp_ids=stamp_ids)
        owned: list[int] = []
        recent: list[int] = []
        if self.stamps is not None:
            earned = await self.stamps.list_earned(penguin_id)
            owned = [row.stamp_id for row in earned]
            recent = [row.stamp_id for row in earned if row.is_recent]
        settle = rules.settle(
            score,
            owned_stamp_ids=owned,
            recent_stamp_ids=recent,
            total_stamps=len(owned),
        )
        return settle.coins, settle.stamp_info.as_parts()

    async def _ice_fishing_settle(
        self,
        penguin_id: int,
        score: int,
        *,
        stamp_ids: tuple[int, ...],
    ) -> tuple[int, tuple[str, int, int, int]]:
        from timesio.domain.games.ice_fishing import IceFishingRules

        rules = IceFishingRules(stamp_ids=stamp_ids)
        owned: list[int] = []
        recent: list[int] = []
        if self.stamps is not None:
            earned = await self.stamps.list_earned(penguin_id)
            owned = [row.stamp_id for row in earned]
            recent = [row.stamp_id for row in earned if row.is_recent]
        settle = rules.settle(
            score,
            owned_stamp_ids=owned,
            recent_stamp_ids=recent,
            total_stamps=len(owned),
        )
        return settle.coins, settle.stamp_info.as_parts()

    async def _cart_surfer_settle(
        self,
        penguin_id: int,
        score: int,
        *,
        stamp_ids: tuple[int, ...],
    ) -> tuple[int, tuple[str, int, int, int]]:
        from timesio.domain.games.cart_surfer import CartSurferRules

        rules = CartSurferRules(stamp_ids=stamp_ids)
        owned: list[int] = []
        recent: list[int] = []
        if self.stamps is not None:
            earned = await self.stamps.list_earned(penguin_id)
            owned = [row.stamp_id for row in earned]
            recent = [row.stamp_id for row in earned if row.is_recent]
        settle = rules.settle(
            score,
            owned_stamp_ids=owned,
            recent_stamp_ids=recent,
            total_stamps=len(owned),
        )
        return settle.coins, settle.stamp_info.as_parts()

    async def _jet_pack_settle(
        self,
        penguin_id: int,
        score: int,
        *,
        stamp_ids: tuple[int, ...],
    ) -> tuple[int, tuple[str, int, int, int]]:
        from timesio.domain.games.jet_pack import JetPackRules

        rules = JetPackRules(stamp_ids=stamp_ids)
        owned: list[int] = []
        recent: list[int] = []
        if self.stamps is not None:
            earned = await self.stamps.list_earned(penguin_id)
            owned = [row.stamp_id for row in earned]
            recent = [row.stamp_id for row in earned if row.is_recent]
        settle = rules.settle(
            score,
            owned_stamp_ids=owned,
            recent_stamp_ids=recent,
            total_stamps=len(owned),
        )
        return settle.coins, settle.stamp_info.as_parts()

    async def _thin_ice_settle(
        self,
        penguin_id: int,
        score: int,
        *,
        stamp_ids: tuple[int, ...],
    ) -> tuple[int, tuple[str, int, int, int]]:
        from timesio.domain.games.thin_ice import ThinIceRules

        rules = ThinIceRules(stamp_ids=stamp_ids)
        owned: list[int] = []
        recent: list[int] = []
        if self.stamps is not None:
            earned = await self.stamps.list_earned(penguin_id)
            owned = [row.stamp_id for row in earned]
            recent = [row.stamp_id for row in earned if row.is_recent]
        settle = rules.settle(
            score,
            owned_stamp_ids=owned,
            recent_stamp_ids=recent,
            total_stamps=len(owned),
        )
        return settle.coins, settle.stamp_info.as_parts()

    async def _pizzatron_settle(
        self,
        penguin_id: int,
        score: int,
        *,
        stamp_ids: tuple[int, ...],
    ) -> tuple[int, tuple[str, int, int, int]]:
        from timesio.domain.games.pizzatron import PizzatronRules

        rules = PizzatronRules(stamp_ids=stamp_ids)
        owned: list[int] = []
        recent: list[int] = []
        if self.stamps is not None:
            earned = await self.stamps.list_earned(penguin_id)
            owned = [row.stamp_id for row in earned]
            recent = [row.stamp_id for row in earned if row.is_recent]
        settle = rules.settle(
            score,
            owned_stamp_ids=owned,
            recent_stamp_ids=recent,
            total_stamps=len(owned),
        )
        return settle.coins, settle.stamp_info.as_parts()

    async def _catchin_waves_settle(
        self,
        penguin_id: int,
        score: int,
        *,
        stamp_ids: tuple[int, ...],
    ) -> tuple[int, tuple[str, int, int, int]]:
        from timesio.domain.games.catchin_waves import CatchinWavesRules

        rules = CatchinWavesRules(stamp_ids=stamp_ids)
        owned: list[int] = []
        recent: list[int] = []
        if self.stamps is not None:
            earned = await self.stamps.list_earned(penguin_id)
            owned = [row.stamp_id for row in earned]
            recent = [row.stamp_id for row in earned if row.is_recent]
        settle = rules.settle(
            score,
            owned_stamp_ids=owned,
            recent_stamp_ids=recent,
            total_stamps=len(owned),
        )
        return settle.coins, settle.stamp_info.as_parts()

    async def _aqua_grabber_settle(
        self,
        penguin_id: int,
        score: int,
        *,
        stamp_ids: tuple[int, ...],
    ) -> tuple[int, tuple[str, int, int, int]]:
        from timesio.domain.games.aqua_grabber import AquaGrabberRules

        rules = AquaGrabberRules(stamp_ids=stamp_ids)
        owned: list[int] = []
        recent: list[int] = []
        if self.stamps is not None:
            earned = await self.stamps.list_earned(penguin_id)
            owned = [row.stamp_id for row in earned]
            recent = [row.stamp_id for row in earned if row.is_recent]
        settle = rules.settle(
            score,
            owned_stamp_ids=owned,
            recent_stamp_ids=recent,
            total_stamps=len(owned),
        )
        return settle.coins, settle.stamp_info.as_parts()

    async def _paint_by_letters_settle(
        self,
        penguin_id: int,
        score: int,
        *,
        room_ext_id: int,
        stamp_ids: tuple[int, ...],
    ) -> tuple[int, tuple[str, int, int, int]]:
        from timesio.domain.games.paint_by_letters import PaintByLettersRules

        rules = PaintByLettersRules.for_room(room_ext_id, stamp_ids=stamp_ids)
        owned: list[int] = []
        recent: list[int] = []
        if self.stamps is not None:
            earned = await self.stamps.list_earned(penguin_id)
            owned = [row.stamp_id for row in earned]
            recent = [row.stamp_id for row in earned if row.is_recent]
        settle = rules.settle(
            score,
            owned_stamp_ids=owned,
            recent_stamp_ids=recent,
            total_stamps=len(owned),
        )
        return settle.coins, settle.stamp_info.as_parts()

    async def leave(
        self,
        session: Session,
        *,
        restore_room: bool = True,
    ) -> MiniGameLeaveResult:
        player = session.player
        if player is None:
            return MiniGameLeaveResult(session=None)
        game = self._by_penguin.pop(player.penguin_id, None)
        player.playing = False
        if game is None:
            return MiniGameLeaveResult(session=None)

        game.phase = MatchPhase.TEARDOWN
        join: JoinResult | None = None
        if restore_room and game.return_ext_id is not None:
            result = await self.rooms.join(session, game.return_ext_id)
            if not isinstance(result, WireError):
                join = result
        return MiniGameLeaveResult(session=game, join=join)

    async def on_room_leave(self, session: Session) -> None:
        """Drop solo session when the penguin leaves the arcade room."""
        player = session.player
        if player is None:
            return
        game = self._by_penguin.get(player.penguin_id)
        if game is None:
            return
        room = self.rooms.room_of(player.penguin_id)
        if room is not None and room.ext_id == game.definition.room_ext_id:
            return
        self._by_penguin.pop(player.penguin_id, None)
        player.playing = False


__all__ = [
    "GameSessionService",
    "MiniGameDefinition",
    "MiniGameEnterResult",
    "MiniGameLeaveResult",
    "MiniGameScoreResult",
    "MiniGameSession",
    "ScoreCreditMode",
]
