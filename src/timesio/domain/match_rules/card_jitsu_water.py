"""Card-Jitsu Water :class:`~timesio.domain.match.MatchRules` board engine.

Clean-room waterfall board for Water Sensei / Dojo Water mats. Behavior oracle
(locked order): Timeline Water wire tokens + Club Penguin wiki PRIMARY; MIT
Houdini ``CardJitsuWaterLogic`` secondary confirmation. No GPL Timeline source.

Inbound ``z#zm`` (handler ``|``-joins args): Timeline request codes ``103`` /
``110`` / ``120`` / ``121``, plus test-only ``cycle_row`` / ``cycle_card`` for
waterfall advancement without a live asyncio timer.

Outbound Water commands use ``&``-joined bodies via
:class:`~timesio.protocol.packets.CardJitsuWaterGameMovePacket` (expanded name; no raw
``%xt%`` f-strings). Live card SoR, stamps/XP/`nr`, and Sensei AI stay deferred.
"""

from __future__ import annotations

import random
from collections.abc import Mapping, MutableMapping, Sequence
from dataclasses import dataclass, field
from typing import Final

from timesio.domain.match import MatchInputResult
from timesio.domain.match_rules.card_jitsu import CARD_JITSU_STARTER_CATALOG, CardJitsuCardDef
from timesio.enums import (
    CardJitsuElement,
    CardJitsuWaterCellType,
    CardJitsuWaterCommand,
    CardJitsuWaterMoveKind,
    CardJitsuWaterOutcome,
    CardJitsuWaterPhase,
    MatchFailureKind,
    MatchRulesKey,
)

# Timeline + wiki Water rooms / arena (content hydrate may override).
# Dojo Water ext_id ``816`` matches Timeline crumbs ``dojowater``, Timeline
# Water ``getRoomByExtId(816)``, and CP wiki room id 816. Room ``813`` is
# Gold Mine (``cavemine``) — not Dojo Water.
WATER_SENSEI_ROOM_EXT_ID = 954
DOJO_WATER_EXT_ID = 816
CARD_JITSU_WATER_ARENA_EXT_ID = 995
# Remapped off Timeline Water mats 300–303 (collide with Cove Treasure Hunt
# tables 300–307) and Fire mats 400–403 / Ski Hill 100–103 / igloo 200–300.
WATER_MAT_DEFS: tuple[tuple[int, int], ...] = (
    (410, 2),
    (411, 2),
    (412, 3),
    (413, 4),
)
WATER_MAT_WADDLE_IDS: tuple[int, ...] = tuple(waddle_id for waddle_id, _ in WATER_MAT_DEFS)

# Settle sized for MatchSettler ÷10.
CARD_JITSU_WATER_WIN_SCORE = 100
CARD_JITSU_WATER_SECOND_SCORE = 50
CARD_JITSU_WATER_THIRD_SCORE = 30
CARD_JITSU_WATER_LOSS_SCORE = 0

WATER_MIN_COLUMNS = 5
WATER_MAX_COLUMNS = 7
WATER_MAX_ROWS = 9
WATER_VISIBLE_EMPTY_ROWS = 2
WATER_START_ELEMENT_ROWS = 1
WATER_RANDOM_ROWS = 5
WATER_HAND_SIZE = 5
WATER_HAND_CAP = 9
WATER_CELL_AMOUNT_MAX = 20
WATER_POWER_CARD_MIN_VALUE = 9
WATER_POWER_NEIGHBOR_AMOUNT = 4
WATER_BOARD_VELOCITY_SLOPE = 0.5
# Client-shaped velocity stubs (period tuning stays deferred with live timers).
WATER_BOARD_VELOCITY_X = 6000
WATER_CARD_VELOCITY_X = 60_000

_ELEMENT_TO_CELL: Mapping[CardJitsuElement, CardJitsuWaterCellType] = {
    CardJitsuElement.FIRE: CardJitsuWaterCellType.FIRE,
    CardJitsuElement.WATER: CardJitsuWaterCellType.WATER,
    CardJitsuElement.SNOW: CardJitsuWaterCellType.SNOW,
}
_CELL_TO_ELEMENT: Mapping[CardJitsuWaterCellType, CardJitsuElement] = {
    CardJitsuWaterCellType.FIRE: CardJitsuElement.FIRE,
    CardJitsuWaterCellType.WATER: CardJitsuElement.WATER,
    CardJitsuWaterCellType.SNOW: CardJitsuElement.SNOW,
}

# Vanilla-ish amount distribution (Houdini secondary).
_AMOUNT_DISTRIBUTION: Final[tuple[int, ...]] = (
    2,
    2,
    3,
    3,
    3,
    4,
    4,
    4,
    4,
    5,
    5,
    5,
    5,
    5,
    5,
    6,
    6,
    6,
    7,
    8,
)

_PLACE_SCORES: Final[tuple[int, ...]] = (
    CARD_JITSU_WATER_WIN_SCORE,
    CARD_JITSU_WATER_SECOND_SCORE,
    CARD_JITSU_WATER_THIRD_SCORE,
    CARD_JITSU_WATER_LOSS_SCORE,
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


def water_column_count(seat_count: int) -> int:
    """2 seats → 5 columns; 3–4 seats → 7 (wiki / Houdini)."""
    if seat_count <= 2:
        return WATER_MIN_COLUMNS
    return WATER_MAX_COLUMNS


def water_start_columns(seat_count: int, columns: int) -> tuple[int, ...]:
    """Starting column indices for each seat on the first empty playable row."""
    del columns
    if seat_count <= 3:
        starts = (1, 3, 5)
        return starts[:seat_count]
    return (1, 2, 4, 5)[:seat_count]


def parse_card_jitsu_water_move(
    move: str,
) -> tuple[CardJitsuWaterMoveKind, int | None] | None:
    """Parse Water inbound tokens.

    Accepted forms (handler ``|``-joins XT args):
    - ``103`` / ``ready``
    - ``110|<hand_id>``
    - ``120|<cell_id>``
    - ``121|<cell_id>``
    - ``cycle_row`` / ``cycle_card`` (authoritative tick without live timers)
    """
    text = move.strip().lower()
    if not text:
        return None
    parts = [p for p in text.replace(",", "|").replace(" ", "|").split("|") if p]
    if not parts:
        return None
    head = parts[0]
    if head in {"ready", CardJitsuWaterMoveKind.READY.value}:
        return CardJitsuWaterMoveKind.READY, None
    if head == CardJitsuWaterMoveKind.CYCLE_ROW.value:
        return CardJitsuWaterMoveKind.CYCLE_ROW, None
    if head == CardJitsuWaterMoveKind.CYCLE_CARD.value:
        return CardJitsuWaterMoveKind.CYCLE_CARD, None
    try:
        kind = CardJitsuWaterMoveKind(head)
    except ValueError:
        return None
    if kind in {
        CardJitsuWaterMoveKind.SELECT_CARD,
        CardJitsuWaterMoveKind.MOVE,
        CardJitsuWaterMoveKind.THROW,
    }:
        if len(parts) < 2:
            return None
        try:
            return kind, int(parts[1])
        except ValueError:
            return None
    return kind, None


def _cell_uid(row_uid: int, col: int) -> int:
    return row_uid * 10 + col


def _serialize_cell(cell: Mapping[str, object]) -> str:
    return f"{_as_int(cell['uid'])}-{_as_int(cell['type'])}-{_as_int(cell['amount'])}"


def _serialize_row(row: Mapping[str, object]) -> str:
    cells = row["cells"]
    assert isinstance(cells, list)
    return ",".join(_serialize_cell(cell) for cell in cells if isinstance(cell, Mapping))


def serialize_water_board(rows: Sequence[Mapping[str, object]]) -> str:
    """Board wire: ``row,row,…`` with cells ``uid-type-amount``."""
    return "|".join(_serialize_row(row) for row in rows)


def _new_cell(
    *,
    uid: int,
    cell_type: CardJitsuWaterCellType,
    amount: int,
    has_player: bool = False,
) -> dict[str, object]:
    return {
        "uid": uid,
        "type": int(cell_type),
        "amount": amount,
        "has_player": has_player,
    }


def _random_amount(rng: random.Random) -> int:
    return rng.choice(_AMOUNT_DISTRIBUTION)


def _generate_row(
    *,
    row_uid: int,
    columns: int,
    empty: bool,
    start: bool,
    rng: random.Random,
) -> dict[str, object]:
    cells: list[dict[str, object]] = []
    for col in range(columns):
        if empty:
            cell_type = CardJitsuWaterCellType.EMPTY
            amount = 0
        else:
            cell_type = CardJitsuWaterCellType(rng.randint(0, 2))
            amount = 2 if start else _random_amount(rng)
        cells.append(
            _new_cell(uid=_cell_uid(row_uid, col), cell_type=cell_type, amount=amount)
        )
    return {"uid": row_uid, "cells": cells}


def _rows(state: Mapping[str, object]) -> list[dict[str, object]]:
    raw = state["rows"]
    if not isinstance(raw, list):
        raise TypeError("water rows must be a list")
    return [row for row in raw if isinstance(row, dict)]


def _rows_by_id(state: Mapping[str, object]) -> dict[int, dict[str, object]]:
    return {_as_int(row["uid"]): row for row in _rows(state)}


def _find_cell(state: Mapping[str, object], cell_uid: int) -> dict[str, object] | None:
    row_uid = cell_uid // 10
    col = cell_uid % 10
    row = _rows_by_id(state).get(row_uid)
    if row is None:
        return None
    cells = row["cells"]
    if not isinstance(cells, list) or col < 0 or col >= len(cells):
        return None
    cell = cells[col]
    return cell if isinstance(cell, dict) else None


def _nearby_cells(state: Mapping[str, object], cell_uid: int) -> list[dict[str, object]]:
    columns = _as_int(state.get("columns"), WATER_MIN_COLUMNS)
    row_uid = cell_uid // 10
    col = cell_uid % 10
    by_id = _rows_by_id(state)
    if row_uid not in by_id:
        return []
    nearby: list[dict[str, object]] = []
    seen: set[int] = set()
    for i in range(max(0, col - 1), min(columns, col + 2)):
        for other_row in (row_uid - 1, row_uid + 1):
            if other_row not in by_id:
                continue
            cells = by_id[other_row]["cells"]
            if not isinstance(cells, list) or i >= len(cells):
                continue
            cell = cells[i]
            if isinstance(cell, dict) and _as_int(cell["uid"]) not in seen:
                nearby.append(cell)
                seen.add(_as_int(cell["uid"]))
        if i != col:
            cells = by_id[row_uid]["cells"]
            if isinstance(cells, list) and i < len(cells):
                cell = cells[i]
                if isinstance(cell, dict) and _as_int(cell["uid"]) not in seen:
                    nearby.append(cell)
                    seen.add(_as_int(cell["uid"]))
    return nearby


def _can_jump(cell: Mapping[str, object]) -> bool:
    return (
        _as_int(cell.get("type")) == int(CardJitsuWaterCellType.EMPTY)
        and not bool(cell.get("has_player"))
    )


def _update_amount(cell: MutableMapping[str, object], delta: int) -> None:
    amount = max(0, min(_as_int(cell.get("amount")) + delta, WATER_CELL_AMOUNT_MAX))
    cell["amount"] = amount
    if amount == 0:
        cell["type"] = int(CardJitsuWaterCellType.EMPTY)


def _card_vs_cell(card_element: CardJitsuElement, cell_type: int) -> int:
    """0 same / grow, 1 beats / shrink, 2 loses (invalid on occupied element)."""
    card_cell = int(_ELEMENT_TO_CELL[card_element])
    return (card_cell - cell_type + 3) % 3


def _place_score(place: int) -> int:
    if place < 1:
        return CARD_JITSU_WATER_LOSS_SCORE
    index = place - 1
    if index >= len(_PLACE_SCORES):
        return CARD_JITSU_WATER_LOSS_SCORE
    return _PLACE_SCORES[index]


def _alive_seats(state: Mapping[str, object]) -> list[int]:
    alive = state.get("alive")
    if not isinstance(alive, dict):
        return []
    seats: list[int] = []
    for seat, flag in alive.items():
        if bool(flag):
            seats.append(_as_int(seat))
    return seats


def _hand_for(state: Mapping[str, object], seat: int) -> list[dict[str, object]]:
    hands = state.get("hands")
    if not isinstance(hands, dict):
        return []
    raw = hands.get(str(seat), hands.get(seat))
    if not isinstance(raw, list):
        return []
    return [card for card in raw if isinstance(card, dict)]


def _set_hand(state: MutableMapping[str, object], seat: int, hand: list[dict[str, object]]) -> None:
    hands = state.setdefault("hands", {})
    assert isinstance(hands, dict)
    hands[str(seat)] = hand


def _serialize_hand_card(card: Mapping[str, object]) -> str:
    return f"{_as_int(card['catalog_id'])}-{_as_int(card['hand_id'])}"


@dataclass
class CardJitsuWaterMatchRules:
    """Water waterfall board: clear stones, race to the gong, avoid the fall."""

    rules_key: MatchRulesKey = MatchRulesKey.CARD_JITSU_WATER
    rng: random.Random = field(default_factory=random.Random)
    catalog: Sequence[CardJitsuCardDef] = field(default_factory=lambda: CARD_JITSU_STARTER_CATALOG)

    def initial_state(self, seat_count: int) -> MutableMapping[str, object]:
        if seat_count < 2 or seat_count > 4:
            raise ValueError("Card-Jitsu Water supports 2–4 seats")
        columns = water_column_count(seat_count)
        rows: list[dict[str, object]] = []
        row_uid = 0
        for _ in range(WATER_VISIBLE_EMPTY_ROWS):
            row_uid += 1
            rows.append(
                _generate_row(
                    row_uid=row_uid, columns=columns, empty=True, start=False, rng=self.rng
                )
            )
        for _ in range(WATER_START_ELEMENT_ROWS):
            row_uid += 1
            rows.append(
                _generate_row(
                    row_uid=row_uid, columns=columns, empty=False, start=True, rng=self.rng
                )
            )
        for _ in range(WATER_RANDOM_ROWS):
            row_uid += 1
            rows.append(
                _generate_row(
                    row_uid=row_uid, columns=columns, empty=False, start=False, rng=self.rng
                )
            )

        starts = water_start_columns(seat_count, columns)
        positions: dict[str, int] = {}
        alive: dict[str, bool] = {}
        ready: dict[str, bool] = {}
        podium: dict[str, int] = {}
        chosen: dict[str, int | None] = {}
        hands: dict[str, list[dict[str, object]]] = {}
        card_seq = 0
        start_row_cells = rows[1]["cells"]
        assert isinstance(start_row_cells, list)
        for seat, col in enumerate(starts):
            # Start on second empty row (row uid 2 visually near waterfall edge).
            cell = start_row_cells[col]
            assert isinstance(cell, dict)
            cell["has_player"] = True
            positions[str(seat)] = _as_int(cell["uid"])
            alive[str(seat)] = True
            ready[str(seat)] = False
            podium[str(seat)] = 0
            chosen[str(seat)] = None
            hand: list[dict[str, object]] = []
            for _ in range(WATER_HAND_SIZE):
                card_seq += 1
                hand.append(self._draw_card(card_seq))
            hands[str(seat)] = hand

        return {
            "seat_count": seat_count,
            "columns": columns,
            "phase": CardJitsuWaterPhase.COUNTDOWN.value,
            "outcome": CardJitsuWaterOutcome.ONGOING.value,
            "finished": False,
            "row_cumulative": row_uid,
            "rows": rows,
            "positions": positions,
            "alive": alive,
            "ready": ready,
            "podium": podium,
            "chosen": chosen,
            "hands": hands,
            "card_seq": card_seq,
            "next_place": seat_count,
            "board_velocity": [
                WATER_BOARD_VELOCITY_X,
                int(WATER_BOARD_VELOCITY_X * WATER_BOARD_VELOCITY_SLOPE),
            ],
            "card_velocity": [WATER_CARD_VELOCITY_X, 0],
            "sensei": False,
        }

    def _draw_card(self, hand_id: int) -> dict[str, object]:
        card = self.rng.choice(tuple(self.catalog))
        return {
            "catalog_id": card.catalog_id,
            "hand_id": hand_id,
            "element": card.element.value,
            "value": card.value,
            "color": card.color.value,
            "power_id": card.power_id,
        }

    def bootstrap_broadcasts(
        self, state: Mapping[str, object]
    ) -> tuple[tuple[object, ...], ...]:
        """Public ``zm`` bodies to emit when the Water arena becomes ACTIVE."""
        columns = _as_int(state.get("columns"), WATER_MIN_COLUMNS)
        board = serialize_water_board(_rows(state))
        bv = state.get("board_velocity")
        cv = state.get("card_velocity")
        bx, by = (
            (_as_int(bv[0]), _as_int(bv[1]))
            if isinstance(bv, list) and len(bv) >= 2
            else (WATER_BOARD_VELOCITY_X, int(WATER_BOARD_VELOCITY_X * WATER_BOARD_VELOCITY_SLOPE))
        )
        cx, cy = (
            (_as_int(cv[0]), _as_int(cv[1]))
            if isinstance(cv, list) and len(cv) >= 2
            else (WATER_CARD_VELOCITY_X, 0)
        )
        return (
            (CardJitsuWaterCommand.BOARD_INIT.value, columns, board),
            (CardJitsuWaterCommand.BOARD_VELOCITY.value, bx, by),
            (CardJitsuWaterCommand.CARD_VELOCITY.value, cx, cy),
        )

    def bootstrap_unicasts(
        self, state: Mapping[str, object]
    ) -> Mapping[int, tuple[tuple[object, ...], ...]]:
        """Per-seat ``ci`` / ``po`` bodies at ACTIVE start."""
        seat_count = _as_int(state.get("seat_count"), 0)
        out: dict[int, tuple[tuple[object, ...], ...]] = {}
        for seat in range(seat_count):
            hand = _hand_for(state, seat)
            cards = "|".join(_serialize_hand_card(card) for card in hand)
            out[seat] = (
                (CardJitsuWaterCommand.PLAYER_INDEX.value, seat),
                (CardJitsuWaterCommand.CARD_INIT.value, cards),
            )
        return out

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
            return MatchInputResult(accepted=False, reason=MatchFailureKind.WRONG_PHASE)
        seat_count = _as_int(state.get("seat_count"), 0)
        if seat_index < 0 or seat_index >= seat_count:
            return MatchInputResult(accepted=False, reason=MatchFailureKind.INVALID_MOVE)

        parsed = parse_card_jitsu_water_move(move)
        if parsed is None:
            return MatchInputResult(accepted=False, reason=MatchFailureKind.INVALID_MOVE)
        kind, arg = parsed

        if kind is CardJitsuWaterMoveKind.CYCLE_ROW:
            return self._cycle_row(state)
        if kind is CardJitsuWaterMoveKind.CYCLE_CARD:
            return self._cycle_card(state)
        if kind is CardJitsuWaterMoveKind.READY:
            return self._ready(state, seat_index=seat_index)

        alive = state.get("alive")
        if isinstance(alive, dict) and not bool(alive.get(str(seat_index), False)):
            return MatchInputResult(accepted=False, reason=MatchFailureKind.WRONG_PHASE)
        if state.get("phase") != CardJitsuWaterPhase.PLAYING.value:
            return MatchInputResult(accepted=False, reason=MatchFailureKind.WRONG_PHASE)

        if kind is CardJitsuWaterMoveKind.SELECT_CARD:
            assert arg is not None
            return self._select_card(state, seat_index=seat_index, hand_id=arg)
        if kind is CardJitsuWaterMoveKind.MOVE:
            assert arg is not None
            return self._move(state, seat_index=seat_index, cell_uid=arg)
        if kind is CardJitsuWaterMoveKind.THROW:
            assert arg is not None
            return self._throw(state, seat_index=seat_index, cell_uid=arg)
        return MatchInputResult(accepted=False, reason=MatchFailureKind.INVALID_MOVE)

    def _ready(self, state: MutableMapping[str, object], *, seat_index: int) -> MatchInputResult:
        ready = state.setdefault("ready", {})
        assert isinstance(ready, dict)
        ready[str(seat_index)] = True
        seat_count = _as_int(state.get("seat_count"), 0)
        all_ready = all(bool(ready.get(str(seat), False)) for seat in range(seat_count))
        follow: list[tuple[object, ...]] = [
            (CardJitsuWaterCommand.COUNTDOWN_TICK.value, 3 if all_ready else 60)
        ]
        if all_ready and state.get("phase") == CardJitsuWaterPhase.COUNTDOWN.value:
            state["phase"] = CardJitsuWaterPhase.PLAYING.value
            follow.append(self._player_init_tokens(state))
        return MatchInputResult(
            accepted=True,
            finished=False,
            state_payload=self.wire_state(state),
            broadcasts=tuple(follow),
            scores={index: 0 for index in range(seat_count)},
        )

    def _player_init_tokens(self, state: Mapping[str, object]) -> tuple[object, ...]:
        seat_count = _as_int(state.get("seat_count"), 0)
        positions = state.get("positions")
        assert isinstance(positions, dict)
        chunks: list[str] = []
        for seat in range(seat_count):
            cell_uid = _as_int(positions.get(str(seat)), 0)
            col = cell_uid % 10
            # Client display row near the start band (Houdini uses a fixed offset).
            row_display = 6
            chunks.append("|".join((str(seat), f"p{seat}", "1", f"{col},{row_display}")))
        return (CardJitsuWaterCommand.PLAYER_INIT.value, *chunks)

    def _select_card(
        self,
        state: MutableMapping[str, object],
        *,
        seat_index: int,
        hand_id: int,
    ) -> MatchInputResult:
        hand = _hand_for(state, seat_index)
        card = next((c for c in hand if _as_int(c.get("hand_id")) == hand_id), None)
        if card is None:
            return MatchInputResult(
                accepted=True,
                finished=False,
                state_payload=self.wire_state(state),
                private_follow_ups={
                    seat_index: ((CardJitsuWaterCommand.CARD_PICK.value,),),
                },
                scores={i: 0 for i in range(_as_int(state.get("seat_count"), 0))},
            )
        chosen = state.setdefault("chosen", {})
        assert isinstance(chosen, dict)
        chosen[str(seat_index)] = hand_id
        return MatchInputResult(
            accepted=True,
            finished=False,
            state_payload=self.wire_state(state),
            private_follow_ups={
                seat_index: (
                    (CardJitsuWaterCommand.CARD_PICK.value, _serialize_hand_card(card)),
                ),
            },
            scores={i: 0 for i in range(_as_int(state.get("seat_count"), 0))},
        )

    def _fail_throw(
        self,
        state: Mapping[str, object],
        *,
        seat_index: int,
        cell_uid: int,
    ) -> MatchInputResult:
        return MatchInputResult(
            accepted=True,
            finished=False,
            state_payload=self.wire_state(state),
            private_follow_ups={
                seat_index: (
                    (
                        CardJitsuWaterCommand.PLAYER_FAIL.value,
                        f"{seat_index}-{cell_uid}",
                    ),
                ),
            },
            scores={i: 0 for i in range(_as_int(state.get("seat_count"), 0))},
        )

    def _move(
        self,
        state: MutableMapping[str, object],
        *,
        seat_index: int,
        cell_uid: int,
    ) -> MatchInputResult:
        positions = state.get("positions")
        assert isinstance(positions, dict)
        current_uid = _as_int(positions.get(str(seat_index)), -1)
        playable = {_as_int(c["uid"]): c for c in _nearby_cells(state, current_uid)}
        if cell_uid not in playable or not _can_jump(playable[cell_uid]):
            return self._fail_throw(state, seat_index=seat_index, cell_uid=cell_uid)

        current = _find_cell(state, current_uid)
        target = playable[cell_uid]
        if current is not None:
            current["has_player"] = False
        target["has_player"] = True
        positions[str(seat_index)] = cell_uid

        follow: list[tuple[object, ...]] = []
        finished = False
        scores = {i: 0 for i in range(_as_int(state.get("seat_count"), 0))}
        rows = _rows(state)
        if rows and (_as_int(rows[-1]["uid"]) - WATER_VISIBLE_EMPTY_ROWS) == (cell_uid // 10):
            finished, scores, follow = self._finish_gong(state, winner=seat_index)

        broadcasts = [
            (CardJitsuWaterCommand.PLAYER_MOVE.value, f"{seat_index}-{cell_uid}"),
            *follow,
        ]
        return MatchInputResult(
            accepted=True,
            finished=finished,
            state_payload=self.wire_state(state),
            broadcasts=tuple(broadcasts),
            scores=scores,
        )

    def _throw(
        self,
        state: MutableMapping[str, object],
        *,
        seat_index: int,
        cell_uid: int,
    ) -> MatchInputResult:
        positions = state.get("positions")
        assert isinstance(positions, dict)
        current_uid = _as_int(positions.get(str(seat_index)), -1)
        playable = {_as_int(c["uid"]): c for c in _nearby_cells(state, current_uid)}
        if cell_uid not in playable:
            return self._fail_throw(state, seat_index=seat_index, cell_uid=cell_uid)
        cell = playable[cell_uid]
        if bool(cell.get("has_player")):
            return self._fail_throw(state, seat_index=seat_index, cell_uid=cell_uid)

        chosen = state.get("chosen")
        assert isinstance(chosen, dict)
        hand_id = chosen.get(str(seat_index))
        if hand_id is None:
            return self._fail_throw(state, seat_index=seat_index, cell_uid=cell_uid)
        hand = _hand_for(state, seat_index)
        card = next((c for c in hand if _as_int(c.get("hand_id")) == _as_int(hand_id)), None)
        if card is None:
            return self._fail_throw(state, seat_index=seat_index, cell_uid=cell_uid)

        try:
            element = CardJitsuElement(str(card["element"]))
        except ValueError:
            return self._fail_throw(state, seat_index=seat_index, cell_uid=cell_uid)
        value = _as_int(card.get("value"), 0)
        cell_type = _as_int(cell.get("type"))

        if cell_type != int(CardJitsuWaterCellType.EMPTY):
            result = _card_vs_cell(element, cell_type)
            if result == 2:
                return self._fail_throw(state, seat_index=seat_index, cell_uid=cell_uid)
            _update_amount(cell, value * (-1 if result == 1 else 1))
        else:
            # Timeline primary: planting on empty creates / grows that element.
            cell["type"] = int(_ELEMENT_TO_CELL[element])
            _update_amount(cell, value)

        chosen[str(seat_index)] = None
        affected: list[dict[str, object]] = [cell]
        if value >= WATER_POWER_CARD_MIN_VALUE:
            for neighbor in _nearby_cells(state, cell_uid):
                if bool(neighbor.get("has_player")):
                    continue
                n_type = _as_int(neighbor.get("type"))
                if n_type == int(CardJitsuWaterCellType.EMPTY):
                    continue
                n_result = _card_vs_cell(element, n_type)
                if n_result == 2:
                    continue
                _update_amount(
                    neighbor,
                    WATER_POWER_NEIGHBOR_AMOUNT * (-1 if n_result == 1 else 1),
                )
                affected.append(neighbor)

        element_cell = int(_ELEMENT_TO_CELL[element])
        cells_wire = "|".join(_serialize_cell(item) for item in affected)
        return MatchInputResult(
            accepted=True,
            finished=False,
            state_payload=self.wire_state(state),
            broadcasts=(
                (
                    CardJitsuWaterCommand.PLAYER_THROW.value,
                    seat_index,
                    f"{element_cell}-{cell_uid}",
                    cells_wire,
                ),
            ),
            scores={i: 0 for i in range(_as_int(state.get("seat_count"), 0))},
        )

    def _cycle_row(self, state: MutableMapping[str, object]) -> MatchInputResult:
        if state.get("phase") == CardJitsuWaterPhase.FINISHED.value:
            return MatchInputResult(accepted=False, reason=MatchFailureKind.WRONG_PHASE)
        columns = _as_int(state.get("columns"), WATER_MIN_COLUMNS)
        row_uid = _as_int(state.get("row_cumulative"), 0) + 1
        state["row_cumulative"] = row_uid
        new_row = _generate_row(
            row_uid=row_uid, columns=columns, empty=False, start=False, rng=self.rng
        )
        rows = _rows(state)
        rows.append(new_row)
        state["rows"] = rows

        follow: list[tuple[object, ...]] = []
        scores = {i: 0 for i in range(_as_int(state.get("seat_count"), 0))}
        finished = False
        dropped: dict[str, object] | None = None
        if len(rows) > WATER_MAX_ROWS:
            dropped = rows.pop(0)
            state["rows"] = rows

        if dropped is not None:
            kill_chunks: list[str] = []
            positions = state.get("positions")
            alive = state.get("alive")
            podium = state.get("podium")
            assert isinstance(positions, dict)
            assert isinstance(alive, dict)
            assert isinstance(podium, dict)
            drop_uid = _as_int(dropped["uid"])
            victims = [
                seat
                for seat in _alive_seats(state)
                if _as_int(positions.get(str(seat)), -1) // 10 == drop_uid
            ]
            for seat in victims:
                place = _as_int(state.get("next_place"), len(_alive_seats(state)))
                state["next_place"] = place - 1
                alive[str(seat)] = False
                podium[str(seat)] = place
                kill_chunks.append(
                    f"{CardJitsuWaterCommand.PLAYER_KILL.value}&{seat}&{place}&00&false"
                )
            if kill_chunks:
                # Timeline joins multi-kill with ``:`` inside one zm body.
                follow.append((":".join(kill_chunks),))
            remaining = _alive_seats(state)
            if len(remaining) == 1:
                finished, scores, win_follow = self._finish_last_standing(
                    state, winner=remaining[0]
                )
                follow.extend(win_follow)
            elif len(remaining) == 0:
                state["finished"] = True
                state["phase"] = CardJitsuWaterPhase.FINISHED.value
                state["outcome"] = CardJitsuWaterOutcome.FINISHED.value
                finished = True
                scores = {
                    i: CARD_JITSU_WATER_LOSS_SCORE
                    for i in range(_as_int(state.get("seat_count"), 0))
                }

        follow.append((CardJitsuWaterCommand.BOARD_NEW_ROW.value, _serialize_row(new_row)))
        return MatchInputResult(
            accepted=True,
            finished=finished,
            state_payload=self.wire_state(state),
            broadcasts=tuple(follow),
            scores=scores,
        )

    def _cycle_card(self, state: MutableMapping[str, object]) -> MatchInputResult:
        seat_count = _as_int(state.get("seat_count"), 0)
        alive = state.get("alive")
        private: dict[int, list[tuple[object, ...]]] = {}
        for seat in range(seat_count):
            if not isinstance(alive, dict) or not bool(alive.get(str(seat), False)):
                continue
            hand = list(_hand_for(state, seat))
            card_seq = _as_int(state.get("card_seq"), 0) + 1
            state["card_seq"] = card_seq
            card = self._draw_card(card_seq)
            if len(hand) > WATER_HAND_CAP:
                popped = hand.pop(0)
                chosen = state.get("chosen")
                if isinstance(chosen, dict) and chosen.get(str(seat)) == popped.get("hand_id"):
                    chosen[str(seat)] = None
            hand.append(card)
            _set_hand(state, seat, hand)
            private[seat] = [
                (CardJitsuWaterCommand.CARD_ADD.value, _serialize_hand_card(card)),
            ]
        return MatchInputResult(
            accepted=True,
            finished=False,
            state_payload=self.wire_state(state),
            private_follow_ups={seat: tuple(msgs) for seat, msgs in private.items()},
            scores={i: 0 for i in range(seat_count)},
        )

    def _finish_gong(
        self,
        state: MutableMapping[str, object],
        *,
        winner: int,
    ) -> tuple[bool, dict[int, int], list[tuple[object, ...]]]:
        state["finished"] = True
        state["phase"] = CardJitsuWaterPhase.FINISHED.value
        state["outcome"] = CardJitsuWaterOutcome.FINISHED.value
        alive = state.get("alive")
        podium = state.get("podium")
        positions = state.get("positions")
        assert isinstance(alive, dict)
        assert isinstance(podium, dict)
        assert isinstance(positions, dict)
        alive[str(winner)] = False
        podium[str(winner)] = 1
        follow: list[tuple[object, ...]] = [
            (CardJitsuWaterCommand.GAME_WON.value, winner, 1, "00", "false"),
        ]
        # Remaining seats place by distance to gong (higher row uid = closer), then left.
        others = [seat for seat in _alive_seats(state) if seat != winner]
        others.sort(
            key=lambda seat: (
                -(_as_int(positions.get(str(seat)), 0) // 10),
                _as_int(positions.get(str(seat)), 0) % 10,
            )
        )
        place = 2
        for seat in others:
            alive[str(seat)] = False
            podium[str(seat)] = place
            follow.append(
                (CardJitsuWaterCommand.PLAYER_DROWNED.value, seat, place, "00", "false")
            )
            place += 1
        seat_count = _as_int(state.get("seat_count"), 0)
        scores = {
            seat: _place_score(_as_int(podium.get(str(seat)), 0)) for seat in range(seat_count)
        }
        return True, scores, follow

    def _finish_last_standing(
        self,
        state: MutableMapping[str, object],
        *,
        winner: int,
    ) -> tuple[bool, dict[int, int], list[tuple[object, ...]]]:
        state["finished"] = True
        state["phase"] = CardJitsuWaterPhase.FINISHED.value
        state["outcome"] = CardJitsuWaterOutcome.FINISHED.value
        alive = state.get("alive")
        podium = state.get("podium")
        assert isinstance(alive, dict)
        assert isinstance(podium, dict)
        alive[str(winner)] = False
        podium[str(winner)] = 1
        seat_count = _as_int(state.get("seat_count"), 0)
        scores = {
            seat: (
                CARD_JITSU_WATER_WIN_SCORE
                if seat == winner
                else _place_score(_as_int(podium.get(str(seat)), seat_count))
            )
            for seat in range(seat_count)
        }
        follow: list[tuple[object, ...]] = [
            (CardJitsuWaterCommand.GAME_WON.value, winner, 1, "00", "false"),
        ]
        return True, scores, follow

    def forfeit(
        self,
        state: MutableMapping[str, object],
        *,
        seat_index: int,
        penguin_id: int,
    ) -> MatchInputResult:
        del penguin_id
        seat_count = _as_int(state.get("seat_count"), 0)
        alive = state.setdefault("alive", {})
        podium = state.setdefault("podium", {})
        assert isinstance(alive, dict)
        assert isinstance(podium, dict)
        if bool(alive.get(str(seat_index), False)):
            place = _as_int(state.get("next_place"), seat_count)
            state["next_place"] = max(1, place - 1)
            alive[str(seat_index)] = False
            podium[str(seat_index)] = place
            positions = state.get("positions")
            cell_uid = (
                _as_int(positions.get(str(seat_index)), -1)
                if isinstance(positions, dict)
                else -1
            )
            current = _find_cell(state, cell_uid)
            if current is not None:
                current["has_player"] = False

        remaining = _alive_seats(state)
        follow: list[tuple[object, ...]] = []
        finished = False
        scores = {i: 0 for i in range(seat_count)}
        if len(remaining) <= 1:
            if len(remaining) == 1:
                finished, scores, follow = self._finish_last_standing(
                    state, winner=remaining[0]
                )
                scores[seat_index] = CARD_JITSU_WATER_LOSS_SCORE
            else:
                state["finished"] = True
                state["phase"] = CardJitsuWaterPhase.FINISHED.value
                state["outcome"] = CardJitsuWaterOutcome.FINISHED.value
                finished = True
                scores = {
                    i: (
                        CARD_JITSU_WATER_LOSS_SCORE
                        if i == seat_index
                        else _place_score(_as_int(podium.get(str(i)), 0))
                    )
                    for i in range(seat_count)
                }
        broadcasts = [
            (
                CardJitsuWaterCommand.PLAYER_KILL.value,
                seat_index,
                _as_int(podium.get(str(seat_index)), seat_count),
                "00",
                "false",
            ),
            *follow,
        ]
        return MatchInputResult(
            accepted=True,
            finished=finished,
            state_payload=self.wire_state(state),
            broadcasts=tuple(broadcasts),
            scores=scores,
        )

    def wire_state(self, state: Mapping[str, object]) -> tuple[object, ...]:
        """Compact ``gz`` payload: seats, columns, phase, finished, board, positions."""
        positions = state.get("positions")
        pos_csv = ""
        if isinstance(positions, dict):
            seat_count = _as_int(state.get("seat_count"), 0)
            pos_csv = ",".join(
                str(_as_int(positions.get(str(seat)), -1)) for seat in range(seat_count)
            )
        return (
            _as_int(state.get("seat_count"), 0),
            _as_int(state.get("columns"), 0),
            str(state.get("phase", "")),
            1 if state.get("finished") else 0,
            serialize_water_board(_rows(state)) if "rows" in state else "",
            pos_csv,
        )


__all__ = [
    "CARD_JITSU_WATER_ARENA_EXT_ID",
    "CARD_JITSU_WATER_LOSS_SCORE",
    "CARD_JITSU_WATER_SECOND_SCORE",
    "CARD_JITSU_WATER_THIRD_SCORE",
    "CARD_JITSU_WATER_WIN_SCORE",
    "CardJitsuWaterMatchRules",
    "DOJO_WATER_EXT_ID",
    "WATER_MAT_DEFS",
    "WATER_MAT_WADDLE_IDS",
    "WATER_SENSEI_ROOM_EXT_ID",
    "parse_card_jitsu_water_move",
    "serialize_water_board",
    "water_column_count",
    "water_start_columns",
]
