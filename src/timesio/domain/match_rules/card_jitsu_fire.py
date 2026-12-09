"""Card-Jitsu Fire :class:`~timesio.domain.match.MatchRules` board engine.

Clean-room Fire board / energy / battle semantics for Dojo Fire mats and Fire
Sensei. Behavior oracle: Club Penguin wiki + Timeline wire tokens (primary);
MIT Houdini ``CardJitsuFireLogic`` board layout / resolve math (secondary) —
no GPL Timeline source.

Inbound ``z#zm`` tokens: ``is`` / ``cb`` / ``ct`` / ``co`` / ``cc`` / ``ir``.
Outbound Fire ``zm`` fan-out uses expanded
:class:`~timesio.protocol.packets.CardJitsuFireGameMovePacket` (subtoken-first).

Sensei deep AI (rank-gated unbeatable picks), live card catalogs, stamps / Fire
XP, and 22s auto-play timeouts stay deferred.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping, MutableMapping, Sequence
from dataclasses import dataclass, field

from timesio.domain.match import MatchInputResult
from timesio.domain.match_rules.card_jitsu import round_winner_seat
from timesio.enums import (
    CardJitsuElement,
    CardJitsuFireBattleType,
    CardJitsuFireMoveKind,
    CardJitsuFireOutcome,
    CardJitsuFirePhase,
    CardJitsuFireTileSymbol,
    MatchFailureKind,
    MatchRulesKey,
)

# Timeline Fire rooms / arena (content hydrate may override).
FIRE_SENSEI_ROOM_EXT_ID = 953
DOJO_FIRE_EXT_ID = 812
CARD_JITSU_FIRE_ARENA_EXT_ID = 997
# Remapped off Timeline Fire mats 300–303 (collide with Cove Treasure Hunt
# tables 300–307) and Ski Hill sled waddles 100–103 / igloo clamp 200–300.
FIRE_MAT_DEFS: tuple[tuple[int, int], ...] = (
    (400, 2),
    (401, 2),
    (402, 3),
    (403, 4),
)
FIRE_MAT_WADDLE_IDS: tuple[int, ...] = tuple(waddle_id for waddle_id, _ in FIRE_MAT_DEFS)

FIRE_BOARD_SPACES = 16
FIRE_START_ENERGY = 6
FIRE_HAND_SIZE = 5
FIRE_MAX_CARD_VALUE = 12

# Public CP board ring (also confirmed by MIT Houdini DefaultTiles / Board).
FIRE_BOARD_TILES: tuple[CardJitsuFireTileSymbol, ...] = (
    CardJitsuFireTileSymbol.BATTLE,
    CardJitsuFireTileSymbol.SNOW,
    CardJitsuFireTileSymbol.WATER,
    CardJitsuFireTileSymbol.FIRE,
    CardJitsuFireTileSymbol.CYCLE,
    CardJitsuFireTileSymbol.SNOW,
    CardJitsuFireTileSymbol.FIRE,
    CardJitsuFireTileSymbol.WATER,
    CardJitsuFireTileSymbol.BATTLE,
    CardJitsuFireTileSymbol.SNOW,
    CardJitsuFireTileSymbol.WATER,
    CardJitsuFireTileSymbol.FIRE,
    CardJitsuFireTileSymbol.CYCLE,
    CardJitsuFireTileSymbol.WATER,
    CardJitsuFireTileSymbol.SNOW,
    CardJitsuFireTileSymbol.FIRE,
)
FIRE_DEFAULT_TILES: tuple[int, ...] = (0, 8, 4, 12)

# Settle sized for MatchSettler ÷10.
CARD_JITSU_FIRE_WIN_SCORE = 100
CARD_JITSU_FIRE_SECOND_SCORE = 50
CARD_JITSU_FIRE_THIRD_SCORE = 30
CARD_JITSU_FIRE_LOSS_SCORE = 0
CARD_JITSU_FIRE_PLACE_SCORES: Mapping[int, int] = {
    1: CARD_JITSU_FIRE_WIN_SCORE,
    2: CARD_JITSU_FIRE_SECOND_SCORE,
    3: CARD_JITSU_FIRE_THIRD_SCORE,
    4: CARD_JITSU_FIRE_LOSS_SCORE,
}

# Synthetic deal catalog — live ninja card SoR stays deferred (deal/power worker).
_SYNTHETIC_CATALOG: tuple[tuple[int, CardJitsuElement, int], ...] = (
    (101, CardJitsuElement.FIRE, 2),
    (102, CardJitsuElement.FIRE, 5),
    (103, CardJitsuElement.FIRE, 8),
    (104, CardJitsuElement.FIRE, 11),
    (201, CardJitsuElement.WATER, 2),
    (202, CardJitsuElement.WATER, 5),
    (203, CardJitsuElement.WATER, 8),
    (204, CardJitsuElement.WATER, 11),
    (301, CardJitsuElement.SNOW, 2),
    (302, CardJitsuElement.SNOW, 5),
    (303, CardJitsuElement.SNOW, 8),
    (304, CardJitsuElement.SNOW, 11),
    (105, CardJitsuElement.FIRE, 6),
    (205, CardJitsuElement.WATER, 6),
    (305, CardJitsuElement.SNOW, 6),
)


def _as_int(value: object, default: int = 0) -> int:
    if isinstance(value, bool):
        return int(value)
    if isinstance(value, int):
        return value
    if isinstance(value, float):
        return int(value)
    if isinstance(value, str) and value.strip():
        try:
            return int(value)
        except ValueError:
            return default
    return default


def _csv_ints(values: Sequence[int]) -> str:
    return ",".join(str(v) for v in values)


def _csv_objects(values: Sequence[object]) -> str:
    return ",".join(str(v) for v in values)


def parse_card_jitsu_fire_move(
    move: str,
) -> tuple[CardJitsuFireMoveKind, tuple[str, ...]] | None:
    """Parse a Fire board move token.

    Accepted forms (``|`` / ``,`` / space separators):
    - ``is|<tab>`` (spinner tab ``0–6``)
    - ``cb|<tile>`` (land on clockwise / anticlockwise tile)
    - ``ct|<element>`` (``f`` / ``w`` / ``s``)
    - ``co|<seat>``
    - ``cc|<card_index>`` (``0–4``)
    - ``ir``
    """
    text = move.strip().lower()
    if not text:
        return None
    parts = [p for p in text.replace(",", "|").replace(" ", "|").split("|") if p]
    kind_token = parts[0]
    try:
        kind = CardJitsuFireMoveKind(kind_token)
    except ValueError:
        return None
    rest = tuple(parts[1:])
    if kind is CardJitsuFireMoveKind.READY:
        return (kind, ()) if not rest else None
    if kind is CardJitsuFireMoveKind.SPINNER and len(rest) == 1:
        return kind, rest
    if kind is CardJitsuFireMoveKind.CHOOSE_BOARD and len(rest) == 1:
        return kind, rest
    if kind is CardJitsuFireMoveKind.CHOOSE_TRUMP and len(rest) == 1:
        return kind, rest
    if kind is CardJitsuFireMoveKind.CHOOSE_OPPONENT and len(rest) == 1:
        return kind, rest
    if kind is CardJitsuFireMoveKind.CHOOSE_CARD and len(rest) == 1:
        return kind, rest
    return None


def _default_spin_cycle() -> Callable[[], int]:
    """Deterministic 1→6 cycle (tests can inject ``spin_chooser``)."""
    box = {"n": 0}

    def _next() -> int:
        box["n"] = (box["n"] % 6) + 1
        return box["n"]

    return _next


def _card_dict(card_id: int, element: CardJitsuElement, value: int) -> dict[str, object]:
    return {"id": card_id, "element": element.value, "value": value}


def _deal_hand(*, seat_index: int, deal_round: int) -> list[dict[str, object]]:
    hand: list[dict[str, object]] = []
    for slot in range(FIRE_HAND_SIZE):
        catalog_index = (seat_index * 3 + deal_round * 5 + slot) % len(_SYNTHETIC_CATALOG)
        card_id, element, value = _SYNTHETIC_CATALOG[catalog_index]
        # Unique synthetic ids per deal so ``rb`` card CSV stays distinct.
        unique_id = card_id * 1000 + deal_round * 10 + seat_index * FIRE_HAND_SIZE + slot
        hand.append(_card_dict(unique_id, element, value))
    return hand


def _replace_chosen_card(
    deck: list[dict[str, object]],
    *,
    seat_index: int,
    deal_round: int,
    chosen_index: int,
) -> None:
    catalog_index = (seat_index * 7 + deal_round * 11 + chosen_index) % len(_SYNTHETIC_CATALOG)
    card_id, element, value = _SYNTHETIC_CATALOG[catalog_index]
    unique_id = card_id * 1000 + deal_round * 10 + seat_index * FIRE_HAND_SIZE + chosen_index + 50
    deck[chosen_index] = _card_dict(unique_id, element, value)


@dataclass
class CardJitsuFireMatchRules:
    """Fire board rules: spin → land → battle → energy elimination."""

    rules_key: MatchRulesKey = MatchRulesKey.CARD_JITSU_FIRE
    spin_chooser: Callable[[], int] = field(default_factory=_default_spin_cycle)

    def initial_state(self, seat_count: int) -> MutableMapping[str, object]:
        if seat_count < 2 or seat_count > 4:
            raise ValueError("Card-Jitsu Fire supports 2–4 seats")
        energies = {i: FIRE_START_ENERGY for i in range(seat_count)}
        positions = {
            i: FIRE_DEFAULT_TILES[i] for i in range(seat_count)
        }
        decks = {i: _deal_hand(seat_index=i, deal_round=0) for i in range(seat_count)}
        podium = {i: 0 for i in range(seat_count)}
        state: MutableMapping[str, object] = {
            "seat_count": seat_count,
            "phase": CardJitsuFirePhase.SPIN.value,
            "turn_seat": 0,
            "energies": energies,
            "positions": positions,
            "board": [tile.value for tile in FIRE_BOARD_TILES],
            "spin_amount": 0,
            "move_cw": 0,
            "move_ccw": 0,
            "tab_id": None,
            "decks": decks,
            "chosen": {i: None for i in range(seat_count)},
            "ready": {i: False for i in range(seat_count)},
            "battle_type": None,
            "battle_element": None,
            "battlers": [],
            "battle_states": {i: 0 for i in range(seat_count)},
            "podium": podium,
            "finish_slots_left": seat_count,
            "energy_won": {i: 0 for i in range(seat_count)},
            "deal_round": 0,
            "finished": False,
            "outcome": CardJitsuFireOutcome.ONGOING.value,
            "sensei": False,
            "sensei_seat": None,
        }
        self._spin(state)
        return state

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
        seat_count = _as_int(state.get("seat_count"), 0)
        if seat_index < 0 or seat_index >= seat_count:
            return MatchInputResult(
                accepted=False,
                reason=MatchFailureKind.INVALID_MOVE,
            )
        if self._energy(state, seat_index) <= 0:
            return MatchInputResult(
                accepted=False,
                reason=MatchFailureKind.WRONG_PHASE,
            )

        parsed = parse_card_jitsu_fire_move(move)
        if parsed is None:
            return MatchInputResult(
                accepted=False,
                reason=MatchFailureKind.INVALID_MOVE,
            )
        kind, args = parsed
        phase = CardJitsuFirePhase(str(state["phase"]))

        if kind is CardJitsuFireMoveKind.SPINNER:
            return self._handle_spinner(state, seat_index=seat_index, args=args, phase=phase)
        if kind is CardJitsuFireMoveKind.CHOOSE_BOARD:
            return self._handle_choose_board(
                state, seat_index=seat_index, args=args, phase=phase
            )
        if kind is CardJitsuFireMoveKind.CHOOSE_TRUMP:
            return self._handle_choose_trump(
                state, seat_index=seat_index, args=args, phase=phase
            )
        if kind is CardJitsuFireMoveKind.CHOOSE_OPPONENT:
            return self._handle_choose_opponent(
                state, seat_index=seat_index, args=args, phase=phase
            )
        if kind is CardJitsuFireMoveKind.CHOOSE_CARD:
            return self._handle_choose_card(
                state, seat_index=seat_index, args=args, phase=phase
            )
        return self._handle_ready(state, seat_index=seat_index, phase=phase)

    def forfeit(
        self,
        state: MutableMapping[str, object],
        *,
        seat_index: int,
        penguin_id: int,
    ) -> MatchInputResult:
        del penguin_id
        seat_count = _as_int(state.get("seat_count"), 0)
        if seat_index < 0 or seat_index >= seat_count:
            return MatchInputResult(
                accepted=False,
                reason=MatchFailureKind.INVALID_MOVE,
            )
        energies = self._energies(state)
        if energies.get(seat_index, 0) > 0:
            energies[seat_index] = 0
            state["energies"] = energies
            self._assign_podium_place(state, seat_index)

        broadcasts: tuple[tuple[object, ...], ...] = (("cz", seat_index),)
        living = self._living_seats(state)
        if len(living) == 1:
            self._finish_with_winner(state, living[0])
        elif len(living) == 0:
            state["finished"] = True
            state["phase"] = CardJitsuFirePhase.FINISHED.value
            state["outcome"] = CardJitsuFireOutcome.WIN.value
        # ≥2 living → match continues after the forfeit broadcast.
        scores = (
            self._scores_from_podium(state)
            if state.get("finished")
            else {i: 0 for i in range(seat_count)}
        )
        # Forfeit always scores 0 for the leaver (MatchSettler ÷10 → 0 coins).
        scores[seat_index] = CARD_JITSU_FIRE_LOSS_SCORE
        return MatchInputResult(
            accepted=True,
            finished=bool(state.get("finished")),
            state_payload=self.wire_state(state),
            move_args=(seat_index, 0),
            broadcasts=broadcasts,
            scores=scores,
        )

    def wire_state(self, state: Mapping[str, object]) -> tuple[object, ...]:
        """Public Fire snapshot for shared caches (no private deck)."""
        return self._public_wire(state) + ("",)

    def wire_state_for_seat(
        self,
        state: Mapping[str, object],
        seat_index: int,
    ) -> tuple[object, ...]:
        """Seat-private ``gz`` payload including that seat's deck CSV."""
        deck_csv = self._deck_csv(state, seat_index)
        return self._public_wire(state) + (deck_csv,)

    # --- handlers ---

    def _handle_spinner(
        self,
        state: MutableMapping[str, object],
        *,
        seat_index: int,
        args: tuple[str, ...],
        phase: CardJitsuFirePhase,
    ) -> MatchInputResult:
        if phase is not CardJitsuFirePhase.SPIN:
            return MatchInputResult(
                accepted=False,
                reason=MatchFailureKind.WRONG_PHASE,
            )
        if seat_index != _as_int(state.get("turn_seat"), -1):
            return MatchInputResult(
                accepted=False,
                reason=MatchFailureKind.NOT_YOUR_TURN,
            )
        if state.get("tab_id") is not None:
            return MatchInputResult(
                accepted=False,
                reason=MatchFailureKind.INVALID_MOVE,
            )
        tab = _as_int(args[0], -1)
        if tab < 0 or tab > 6:
            return MatchInputResult(
                accepted=False,
                reason=MatchFailureKind.INVALID_MOVE,
            )
        state["tab_id"] = tab
        state["phase"] = CardJitsuFirePhase.LAND.value
        broadcasts = (
            (CardJitsuFireMoveKind.SPINNER.value, seat_index, tab),
        )
        return MatchInputResult(
            accepted=True,
            finished=False,
            state_payload=self.wire_state(state),
            move_args=(seat_index, CardJitsuFireMoveKind.SPINNER.value, tab),
            broadcasts=broadcasts,
            scores=self._zero_scores(state),
        )

    def _handle_choose_board(
        self,
        state: MutableMapping[str, object],
        *,
        seat_index: int,
        args: tuple[str, ...],
        phase: CardJitsuFirePhase,
    ) -> MatchInputResult:
        if phase not in {CardJitsuFirePhase.LAND, CardJitsuFirePhase.SPIN}:
            return MatchInputResult(
                accepted=False,
                reason=MatchFailureKind.WRONG_PHASE,
            )
        if seat_index != _as_int(state.get("turn_seat"), -1):
            return MatchInputResult(
                accepted=False,
                reason=MatchFailureKind.NOT_YOUR_TURN,
            )
        # Allow cb without is when tests force land phase; still require tab for wire.
        if phase is CardJitsuFirePhase.SPIN and state.get("tab_id") is None:
            state["tab_id"] = 0
        tile = _as_int(args[0], -1)
        move_cw = _as_int(state.get("move_cw"), -1)
        move_ccw = _as_int(state.get("move_ccw"), -1)
        if tile not in {move_cw, move_ccw}:
            return MatchInputResult(
                accepted=False,
                reason=MatchFailureKind.INVALID_MOVE,
            )

        positions = self._positions(state)
        positions[seat_index] = tile
        state["positions"] = positions
        tab = state.get("tab_id")
        tab_token = _as_int(tab, 0) if tab is not None else 0
        tile_csv = _csv_ints([positions[i] for i in range(_as_int(state["seat_count"]))])
        broadcasts: list[tuple[object, ...]] = [
            ("ub", seat_index, tile_csv, tab_token),
        ]

        occupants = [
            i
            for i, pos in positions.items()
            if pos == tile and self._energy(state, i) > 0
        ]
        board = self._board(state)
        symbol = CardJitsuFireTileSymbol(board[tile])

        if len(occupants) > 1:
            # Occupied tile → classic duel.
            state["battle_type"] = CardJitsuFireBattleType.DUEL.value
            state["battle_element"] = symbol.value
            others = [i for i in occupants if i != seat_index]
            if len(others) > 1:
                state["phase"] = CardJitsuFirePhase.CHOOSE_OPPONENT.value
                broadcasts.append(
                    ("co", 0, _csv_ints(occupants)),
                )
                return MatchInputResult(
                    accepted=True,
                    finished=False,
                    state_payload=self.wire_state(state),
                    move_args=(seat_index, "ub", tile),
                    broadcasts=tuple(broadcasts),
                    scores=self._zero_scores(state),
                )
            return self._start_duel(
                state,
                seat_index=seat_index,
                opponent=others[0],
                broadcasts=broadcasts,
            )

        if symbol is CardJitsuFireTileSymbol.BATTLE:
            state["battle_type"] = CardJitsuFireBattleType.DUEL.value
            state["battle_element"] = symbol.value
            living = [i for i in self._living_seats(state) if i != seat_index]
            if len(living) > 1:
                state["phase"] = CardJitsuFirePhase.CHOOSE_OPPONENT.value
                choices = [seat_index, *living]
                broadcasts.append(("co", 0, _csv_ints(choices)))
                return MatchInputResult(
                    accepted=True,
                    finished=False,
                    state_payload=self.wire_state(state),
                    move_args=(seat_index, "ub", tile),
                    broadcasts=tuple(broadcasts),
                    scores=self._zero_scores(state),
                )
            if not living:
                return MatchInputResult(
                    accepted=False,
                    reason=MatchFailureKind.INVALID_MOVE,
                )
            return self._start_duel(
                state,
                seat_index=seat_index,
                opponent=living[0],
                broadcasts=broadcasts,
            )

        if symbol is CardJitsuFireTileSymbol.CYCLE:
            state["battle_type"] = CardJitsuFireBattleType.TRUMP.value
            state["phase"] = CardJitsuFirePhase.CHOOSE_TRUMP.value
            broadcasts.append(("ct",))
            return MatchInputResult(
                accepted=True,
                finished=False,
                state_payload=self.wire_state(state),
                move_args=(seat_index, "ct"),
                broadcasts=tuple(broadcasts),
                scores=self._zero_scores(state),
            )

        # Element tile → trump battle for all living seats.
        element = CardJitsuElement(symbol.value)
        return self._start_trump_battle(
            state,
            element=element,
            broadcasts=broadcasts,
            seat_index=seat_index,
        )

    def _handle_choose_trump(
        self,
        state: MutableMapping[str, object],
        *,
        seat_index: int,
        args: tuple[str, ...],
        phase: CardJitsuFirePhase,
    ) -> MatchInputResult:
        if phase is not CardJitsuFirePhase.CHOOSE_TRUMP:
            return MatchInputResult(
                accepted=False,
                reason=MatchFailureKind.WRONG_PHASE,
            )
        if seat_index != _as_int(state.get("turn_seat"), -1):
            return MatchInputResult(
                accepted=False,
                reason=MatchFailureKind.NOT_YOUR_TURN,
            )
        try:
            element = CardJitsuElement(args[0])
        except ValueError:
            return MatchInputResult(
                accepted=False,
                reason=MatchFailureKind.INVALID_MOVE,
            )
        return self._start_trump_battle(
            state,
            element=element,
            broadcasts=[],
            seat_index=seat_index,
        )

    def _handle_choose_opponent(
        self,
        state: MutableMapping[str, object],
        *,
        seat_index: int,
        args: tuple[str, ...],
        phase: CardJitsuFirePhase,
    ) -> MatchInputResult:
        if phase is not CardJitsuFirePhase.CHOOSE_OPPONENT:
            return MatchInputResult(
                accepted=False,
                reason=MatchFailureKind.WRONG_PHASE,
            )
        if seat_index != _as_int(state.get("turn_seat"), -1):
            return MatchInputResult(
                accepted=False,
                reason=MatchFailureKind.NOT_YOUR_TURN,
            )
        opponent = _as_int(args[0], -1)
        if opponent == seat_index or self._energy(state, opponent) <= 0:
            return MatchInputResult(
                accepted=False,
                reason=MatchFailureKind.INVALID_MOVE,
            )
        seat_count = _as_int(state.get("seat_count"), 0)
        if opponent < 0 or opponent >= seat_count:
            return MatchInputResult(
                accepted=False,
                reason=MatchFailureKind.INVALID_MOVE,
            )
        return self._start_duel(
            state,
            seat_index=seat_index,
            opponent=opponent,
            broadcasts=[],
        )

    def _handle_choose_card(
        self,
        state: MutableMapping[str, object],
        *,
        seat_index: int,
        args: tuple[str, ...],
        phase: CardJitsuFirePhase,
    ) -> MatchInputResult:
        if phase is not CardJitsuFirePhase.BATTLE:
            return MatchInputResult(
                accepted=False,
                reason=MatchFailureKind.WRONG_PHASE,
            )
        battlers = self._battlers(state)
        if seat_index not in battlers:
            return MatchInputResult(
                accepted=False,
                reason=MatchFailureKind.INVALID_MOVE,
            )
        chosen = self._chosen(state)
        if chosen.get(seat_index) is not None:
            return MatchInputResult(
                accepted=False,
                reason=MatchFailureKind.INVALID_MOVE,
            )
        card_index = _as_int(args[0], -1)
        if not self._is_card_playable(state, seat_index, card_index):
            return MatchInputResult(
                accepted=False,
                reason=MatchFailureKind.INVALID_MOVE,
            )
        chosen[seat_index] = card_index
        state["chosen"] = chosen
        broadcasts: list[tuple[object, ...]] = [("ic", seat_index)]

        # Thin Sensei auto-pick after human card (board rules only — not deep AI).
        sensei_seat = state.get("sensei_seat")
        if (
            bool(state.get("sensei"))
            and isinstance(sensei_seat, int)
            and sensei_seat in battlers
            and chosen.get(sensei_seat) is None
        ):
            auto = self._first_playable_card(state, sensei_seat)
            if auto is not None:
                chosen[sensei_seat] = auto
                state["chosen"] = chosen
                broadcasts.append(("ic", sensei_seat))

        if any(chosen.get(b) is None for b in battlers):
            return MatchInputResult(
                accepted=True,
                finished=False,
                state_payload=self.wire_state(state),
                move_args=(seat_index, "cc", card_index),
                broadcasts=tuple(broadcasts),
                scores=self._zero_scores(state),
            )

        return self._resolve_battle(state, broadcasts=broadcasts)

    def _handle_ready(
        self,
        state: MutableMapping[str, object],
        *,
        seat_index: int,
        phase: CardJitsuFirePhase,
    ) -> MatchInputResult:
        if phase is not CardJitsuFirePhase.READY:
            return MatchInputResult(
                accepted=False,
                reason=MatchFailureKind.WRONG_PHASE,
            )
        if self._energy(state, seat_index) <= 0:
            return MatchInputResult(
                accepted=False,
                reason=MatchFailureKind.WRONG_PHASE,
            )
        ready = self._ready_map(state)
        ready[seat_index] = True
        state["ready"] = ready

        living = self._living_seats(state)
        if not all(ready.get(i) for i in living):
            return MatchInputResult(
                accepted=True,
                finished=False,
                state_payload=self.wire_state(state),
                move_args=(seat_index, CardJitsuFireMoveKind.READY.value),
                broadcasts=(),
                scores=self._zero_scores(state),
            )

        # Advance turn among living seats.
        self._advance_turn(state)
        self._redeal_after_ready(state)
        self._spin(state)
        state["phase"] = CardJitsuFirePhase.SPIN.value
        for i in living:
            ready[i] = False
        state["ready"] = ready
        state["chosen"] = {i: None for i in range(_as_int(state["seat_count"]))}
        state["battle_type"] = None
        state["battle_element"] = None
        state["battlers"] = []

        turn = _as_int(state.get("turn_seat"), 0)
        spin = (
            f"{_as_int(state['spin_amount'])},"
            f"{_as_int(state['move_cw'])},"
            f"{_as_int(state['move_ccw'])}"
        )
        # Broadcast one ``nt`` per living seat with that seat's deck (shared wire).
        broadcasts: list[tuple[object, ...]] = []
        for i in living:
            broadcasts.append(("nt", turn, spin, self._deck_csv(state, i)))

        # Sensei auto-board when it's the NPC's turn (thin random/cw land).
        if bool(state.get("sensei")) and turn == state.get("sensei_seat"):
            auto = self._auto_sensei_board(state)
            broadcasts.extend(auto)

        return MatchInputResult(
            accepted=True,
            finished=False,
            state_payload=self.wire_state(state),
            move_args=(seat_index, "nt", turn),
            broadcasts=tuple(broadcasts),
            scores=self._zero_scores(state),
        )

    # --- battle helpers ---

    def _start_trump_battle(
        self,
        state: MutableMapping[str, object],
        *,
        element: CardJitsuElement,
        broadcasts: list[tuple[object, ...]],
        seat_index: int,
    ) -> MatchInputResult:
        living = self._living_seats(state)
        state["battle_type"] = CardJitsuFireBattleType.TRUMP.value
        state["battle_element"] = element.value
        state["battlers"] = list(living)
        state["chosen"] = {i: None for i in range(_as_int(state["seat_count"]))}
        state["phase"] = CardJitsuFirePhase.BATTLE.value
        battler_csv = _csv_ints(living)
        broadcasts.append(
            ("sb", CardJitsuFireBattleType.TRUMP.value, battler_csv, element.value)
        )
        return MatchInputResult(
            accepted=True,
            finished=False,
            state_payload=self.wire_state(state),
            move_args=(seat_index, "sb", element.value),
            broadcasts=tuple(broadcasts),
            scores=self._zero_scores(state),
        )

    def _start_duel(
        self,
        state: MutableMapping[str, object],
        *,
        seat_index: int,
        opponent: int,
        broadcasts: list[tuple[object, ...]],
    ) -> MatchInputResult:
        state["battle_type"] = CardJitsuFireBattleType.DUEL.value
        if state.get("battle_element") is None:
            state["battle_element"] = CardJitsuFireTileSymbol.BATTLE.value
        state["battlers"] = [seat_index, opponent]
        state["chosen"] = {i: None for i in range(_as_int(state["seat_count"]))}
        state["phase"] = CardJitsuFirePhase.BATTLE.value
        battler_csv = _csv_ints([seat_index, opponent])
        broadcasts.append(
            (
                "sb",
                CardJitsuFireBattleType.DUEL.value,
                battler_csv,
                state["battle_element"],
            )
        )
        return MatchInputResult(
            accepted=True,
            finished=False,
            state_payload=self.wire_state(state),
            move_args=(seat_index, "sb", opponent),
            broadcasts=tuple(broadcasts),
            scores=self._zero_scores(state),
        )

    def _resolve_battle(
        self,
        state: MutableMapping[str, object],
        *,
        broadcasts: list[tuple[object, ...]],
    ) -> MatchInputResult:
        battle_type = CardJitsuFireBattleType(str(state["battle_type"]))
        battlers = self._battlers(state)
        chosen = self._chosen(state)
        energies = self._energies(state)
        energy_won = self._energy_won(state)
        battle_states = {i: 0 for i in range(_as_int(state["seat_count"]))}

        if battle_type is CardJitsuFireBattleType.DUEL:
            first, second = battlers[0], battlers[1]
            first_card = self._card_at(state, first, self._chosen_index(chosen, first))
            second_card = self._card_at(state, second, self._chosen_index(chosen, second))
            winner = round_winner_seat(
                CardJitsuElement(str(first_card["element"])),
                _as_int(first_card["value"]),
                CardJitsuElement(str(second_card["element"])),
                _as_int(second_card["value"]),
            )
            if winner == 0:
                battle_states[first], battle_states[second] = 4, 1
                energies[first] = energies[first] + 1
                energies[second] = energies[second] - 1
                energy_won[first] = energy_won.get(first, 0) + 1
                state["battle_element"] = first_card["element"]
            elif winner == 1:
                battle_states[first], battle_states[second] = 1, 4
                energies[first] = energies[first] - 1
                energies[second] = energies[second] + 1
                energy_won[second] = energy_won.get(second, 0) + 1
                state["battle_element"] = second_card["element"]
            else:
                battle_states[first] = battle_states[second] = 2
        else:
            element = CardJitsuElement(str(state["battle_element"]))
            values: list[int] = []
            for seat in battlers:
                card = self._card_at(state, seat, self._chosen_index(chosen, seat))
                if CardJitsuElement(str(card["element"])) is element:
                    values.append(_as_int(card["value"]))
                else:
                    values.append(0)
            if all(v == 0 for v in values):
                # Wiki: nobody can play the element → everyone loses 1.
                for seat in battlers:
                    battle_states[seat] = 1
                    energies[seat] = energies[seat] - 1
            else:
                highest = max(values)
                tie = values.count(highest) >= 2
                for seat, value in zip(battlers, values, strict=True):
                    card = self._card_at(state, seat, self._chosen_index(chosen, seat))
                    if CardJitsuElement(str(card["element"])) is not element:
                        battle_states[seat] = 1
                        energies[seat] = energies[seat] - 1
                    elif tie and value == highest:
                        battle_states[seat] = 2
                    elif value == highest:
                        battle_states[seat] = 3
                    else:
                        battle_states[seat] = 1
                        energies[seat] = energies[seat] - 1

        state["energies"] = energies
        state["energy_won"] = energy_won
        state["battle_states"] = battle_states

        for seat in list(battlers):
            if energies.get(seat, 0) <= 0:
                energies[seat] = 0
                self._assign_podium_place(state, seat)
        state["energies"] = energies

        living = self._living_seats(state)
        finished = False
        if len(living) <= 1:
            if len(living) == 1:
                self._finish_with_winner(state, living[0])
            else:
                state["finished"] = True
                state["phase"] = CardJitsuFirePhase.FINISHED.value
                state["outcome"] = CardJitsuFireOutcome.WIN.value
            finished = True
        else:
            state["phase"] = CardJitsuFirePhase.READY.value

        battle_seat_ids = _csv_ints(battlers)
        battle_card_ids = _csv_objects(
            [
                self._card_at(state, s, self._chosen_index(chosen, s))["id"]
                for s in battlers
            ]
        )
        battle_energy = _csv_ints(
            [energies[i] for i in range(_as_int(state["seat_count"]))]
        )
        battle_state_csv = _csv_ints(
            [int(battle_states.get(i, 0)) for i in range(_as_int(state["seat_count"]))]
        )
        podium = self._podium(state)
        finish_positions = _csv_ints(
            [podium[i] for i in range(_as_int(state["seat_count"]))]
        )
        battle_meta = f"{state['battle_type']},{state['battle_element']}"
        # Shared ``rb`` uses seat-0 deck as placeholder; private decks stay on ``nt``/``gz``.
        deck0 = self._deck_csv(state, 0)
        broadcasts.append(
            (
                "rb",
                battle_seat_ids,
                battle_card_ids,
                battle_energy,
                battle_state_csv,
                battle_meta,
                deck0,
                finish_positions,
            )
        )
        if finished:
            broadcasts.append(("zo", finish_positions))

        scores = (
            self._scores_from_podium(state)
            if finished
            else self._zero_scores(state)
        )
        return MatchInputResult(
            accepted=True,
            finished=finished,
            state_payload=self.wire_state(state),
            move_args=(battlers[0], "rb"),
            broadcasts=tuple(broadcasts),
            scores=scores,
        )

    def _auto_sensei_board(
        self,
        state: MutableMapping[str, object],
    ) -> list[tuple[object, ...]]:
        """Thin Sensei board auto: click tab 0 and land clockwise."""
        sensei_seat = state.get("sensei_seat")
        if not isinstance(sensei_seat, int):
            return []
        state["tab_id"] = 0
        state["phase"] = CardJitsuFirePhase.LAND.value
        events: list[tuple[object, ...]] = [
            (CardJitsuFireMoveKind.SPINNER.value, sensei_seat, 0),
        ]
        tile = _as_int(state.get("move_cw"), 0)
        result = self._handle_choose_board(
            state,
            seat_index=sensei_seat,
            args=(str(tile),),
            phase=CardJitsuFirePhase.LAND,
        )
        events.extend(list(result.broadcasts))
        return events

    # --- state accessors / mutations ---

    def _spin(self, state: MutableMapping[str, object]) -> None:
        amount = int(self.spin_chooser())
        if amount < 1 or amount > 6:
            amount = ((amount - 1) % 6) + 1
        turn = _as_int(state.get("turn_seat"), 0)
        positions = self._positions(state)
        pos = positions.get(turn, 0)
        state["spin_amount"] = amount
        state["move_cw"] = (pos + amount) % FIRE_BOARD_SPACES
        state["move_ccw"] = (pos - amount) % FIRE_BOARD_SPACES
        state["tab_id"] = None

    def _advance_turn(self, state: MutableMapping[str, object]) -> None:
        seat_count = _as_int(state.get("seat_count"), 0)
        current = _as_int(state.get("turn_seat"), 0)
        for step in range(1, seat_count + 1):
            candidate = (current + step) % seat_count
            if self._energy(state, candidate) > 0:
                state["turn_seat"] = candidate
                return

    def _redeal_after_ready(self, state: MutableMapping[str, object]) -> None:
        deal_round = _as_int(state.get("deal_round"), 0) + 1
        state["deal_round"] = deal_round
        decks = self._decks(state)
        chosen = self._chosen(state)
        for seat, deck in decks.items():
            pick = chosen.get(seat)
            if isinstance(pick, int) and 0 <= pick < len(deck):
                _replace_chosen_card(
                    deck,
                    seat_index=seat,
                    deal_round=deal_round,
                    chosen_index=pick,
                )
            else:
                decks[seat] = _deal_hand(seat_index=seat, deal_round=deal_round)
        state["decks"] = decks

    def _assign_podium_place(
        self,
        state: MutableMapping[str, object],
        seat_index: int,
    ) -> None:
        podium = self._podium(state)
        if podium.get(seat_index, 0) != 0:
            return
        finish_left = _as_int(state.get("finish_slots_left"), 0)
        podium[seat_index] = finish_left
        state["finish_slots_left"] = finish_left - 1
        state["podium"] = podium

    def _finish_with_winner(
        self,
        state: MutableMapping[str, object],
        winner_seat: int,
    ) -> None:
        podium = self._podium(state)
        podium[winner_seat] = 1
        state["podium"] = podium
        state["finished"] = True
        state["phase"] = CardJitsuFirePhase.FINISHED.value
        state["outcome"] = CardJitsuFireOutcome.WIN.value
        state["finish_slots_left"] = 1

    def _scores_from_podium(self, state: Mapping[str, object]) -> dict[int, int]:
        podium = self._podium(state)
        seat_count = _as_int(state.get("seat_count"), 0)
        scores: dict[int, int] = {}
        for i in range(seat_count):
            place = int(podium.get(i, 0))
            scores[i] = int(CARD_JITSU_FIRE_PLACE_SCORES.get(place, CARD_JITSU_FIRE_LOSS_SCORE))
        return scores

    def _zero_scores(self, state: Mapping[str, object]) -> dict[int, int]:
        return {i: 0 for i in range(_as_int(state.get("seat_count"), 0))}

    def _living_seats(self, state: Mapping[str, object]) -> list[int]:
        return [
            i
            for i in range(_as_int(state.get("seat_count"), 0))
            if self._energy(state, i) > 0
        ]

    def _energy(self, state: Mapping[str, object], seat: int) -> int:
        return self._energies(state).get(seat, 0)

    def _energies(self, state: Mapping[str, object]) -> dict[int, int]:
        raw = state.get("energies") or {}
        if not isinstance(raw, dict):
            raise TypeError("fire energies must be a dict")
        return {int(k): int(v) for k, v in raw.items()}

    def _energy_won(self, state: Mapping[str, object]) -> dict[int, int]:
        raw = state.get("energy_won") or {}
        if not isinstance(raw, dict):
            raise TypeError("fire energy_won must be a dict")
        return {int(k): int(v) for k, v in raw.items()}

    def _battlers(self, state: Mapping[str, object]) -> list[int]:
        raw = state.get("battlers") or []
        if not isinstance(raw, list):
            raise TypeError("fire battlers must be a list")
        return [_as_int(x) for x in raw]

    @staticmethod
    def _chosen_index(chosen: Mapping[int, int | None], seat: int) -> int:
        value = chosen.get(seat)
        if value is None:
            raise TypeError(f"missing chosen card for seat {seat}")
        return int(value)

    def _positions(self, state: Mapping[str, object]) -> dict[int, int]:
        raw = state.get("positions") or {}
        if not isinstance(raw, dict):
            raise TypeError("fire positions must be a dict")
        return {int(k): int(v) for k, v in raw.items()}

    def _board(self, state: Mapping[str, object]) -> list[str]:
        raw = state.get("board")
        if not isinstance(raw, list) or len(raw) != FIRE_BOARD_SPACES:
            raise TypeError("fire board must be a 16-tile list")
        return [str(x) for x in raw]

    def _decks(self, state: Mapping[str, object]) -> dict[int, list[dict[str, object]]]:
        raw = state.get("decks") or {}
        if not isinstance(raw, dict):
            raise TypeError("fire decks must be a dict")
        out: dict[int, list[dict[str, object]]] = {}
        for key, deck in raw.items():
            if not isinstance(deck, list):
                raise TypeError("fire deck must be a list")
            cards: list[dict[str, object]] = []
            for card in deck:
                if not isinstance(card, dict):
                    raise TypeError("fire card must be a dict")
                cards.append(dict(card))
            out[int(key)] = cards
        return out

    def _chosen(self, state: Mapping[str, object]) -> dict[int, int | None]:
        raw = state.get("chosen") or {}
        if not isinstance(raw, dict):
            raise TypeError("fire chosen must be a dict")
        out: dict[int, int | None] = {}
        for key, value in raw.items():
            out[int(key)] = None if value is None else int(value)
        return out

    def _ready_map(self, state: Mapping[str, object]) -> dict[int, bool]:
        raw = state.get("ready") or {}
        if not isinstance(raw, dict):
            raise TypeError("fire ready must be a dict")
        return {int(k): bool(v) for k, v in raw.items()}

    def _podium(self, state: Mapping[str, object]) -> dict[int, int]:
        raw = state.get("podium") or {}
        if not isinstance(raw, dict):
            raise TypeError("fire podium must be a dict")
        return {int(k): int(v) for k, v in raw.items()}

    def _card_at(
        self,
        state: Mapping[str, object],
        seat: int,
        card_index: int,
    ) -> dict[str, object]:
        deck = self._decks(state)[seat]
        return deck[card_index]

    def _deck_csv(self, state: Mapping[str, object], seat_index: int) -> str:
        decks = self._decks(state)
        deck = decks.get(seat_index, [])
        return _csv_objects([card["id"] for card in deck])

    def _is_card_playable(
        self,
        state: Mapping[str, object],
        seat_index: int,
        card_index: int,
    ) -> bool:
        decks = self._decks(state)
        deck = decks.get(seat_index, [])
        if card_index < 0 or card_index >= len(deck):
            return False
        battle_type = state.get("battle_type")
        if battle_type != CardJitsuFireBattleType.TRUMP.value:
            return True
        element = str(state.get("battle_element"))
        card = deck[card_index]
        if str(card["element"]) == element:
            return True
        # Any card allowed when the seat has no matching element.
        return all(str(c["element"]) != element for c in deck)

    def _first_playable_card(
        self,
        state: Mapping[str, object],
        seat_index: int,
    ) -> int | None:
        decks = self._decks(state)
        deck = decks.get(seat_index, [])
        for index in range(len(deck)):
            if self._is_card_playable(state, seat_index, index):
                return index
        return None

    def _public_wire(self, state: Mapping[str, object]) -> tuple[object, ...]:
        seat_count = _as_int(state.get("seat_count"), 0)
        energies = self._energies(state)
        positions = self._positions(state)
        podium = self._podium(state)
        battle_type = state.get("battle_type") or "-"
        battle_element = state.get("battle_element") or "-"
        return (
            _as_int(state.get("turn_seat"), 0),
            _csv_ints([energies.get(i, 0) for i in range(seat_count)]),
            _csv_ints([positions.get(i, 0) for i in range(seat_count)]),
            _as_int(state.get("spin_amount"), 0),
            _as_int(state.get("move_cw"), 0),
            _as_int(state.get("move_ccw"), 0),
            battle_type,
            battle_element,
            _csv_ints([podium.get(i, 0) for i in range(seat_count)]),
            1 if state.get("finished") else 0,
            str(state.get("phase", "")),
        )


__all__ = [
    "CARD_JITSU_FIRE_ARENA_EXT_ID",
    "CARD_JITSU_FIRE_LOSS_SCORE",
    "CARD_JITSU_FIRE_PLACE_SCORES",
    "CARD_JITSU_FIRE_SECOND_SCORE",
    "CARD_JITSU_FIRE_THIRD_SCORE",
    "CARD_JITSU_FIRE_WIN_SCORE",
    "CardJitsuFireMatchRules",
    "DOJO_FIRE_EXT_ID",
    "FIRE_BOARD_SPACES",
    "FIRE_BOARD_TILES",
    "FIRE_DEFAULT_TILES",
    "FIRE_HAND_SIZE",
    "FIRE_MAT_DEFS",
    "FIRE_MAT_WADDLE_IDS",
    "FIRE_SENSEI_ROOM_EXT_ID",
    "FIRE_START_ENERGY",
    "parse_card_jitsu_fire_move",
]
