"""Card-Jitsu mat :class:`~timesio.domain.match.MatchRules`.

Clean-room authoritative two-seat mat rules. Behavior oracle (locked order):
Club Penguin wiki + Timeline session semantics as primary; MIT Houdini
``CardJitsuLogic`` deal / power-id mapping as secondary confirmation. No GPL
Timeline source is copied here.

Deal: each seat holds up to five cards drawn from an in-match starter deck
(crumb SoR ownership stays deferred). Pick selects a hand instance id.
Simultaneous picks → power adjust / on-played / on-scored → elemental RPS
judge → color-bank win (three same element distinct colors, or one of each
element with distinct colors). Simultaneous bank completion → draw.

Settle scores match Find Four magnitudes for :class:`~timesio.domain.match.MatchSettler`
(÷10): win 100 → 10 coins, draw/loss 50 → 5 coins.
"""

from __future__ import annotations

import random
from collections.abc import Mapping, MutableMapping, Sequence
from dataclasses import dataclass, field
from typing import Final

from timesio.domain.match import MatchInputResult
from timesio.enums import (
    CardJitsuColor,
    CardJitsuElement,
    CardJitsuMoveKind,
    CardJitsuOutcome,
    CardJitsuPowerId,
    CardJitsuWinPattern,
    MatchFailureKind,
    MatchRulesKey,
)

CARD_JITSU_BANK_TARGET = 3
CARD_JITSU_WIN_ROUNDS = CARD_JITSU_BANK_TARGET  # back-compat alias
CARD_JITSU_WIN_SCORE = 100
CARD_JITSU_LOSS_SCORE = 50
CARD_JITSU_DRAW_SCORE = 50
CARD_JITSU_MIN_VALUE = 2
CARD_JITSU_MAX_VALUE = 12
CARD_JITSU_HAND_SIZE = 5

# Element beats the listed element (wiki + Houdini RuleSet shape).
_BEATS: Mapping[CardJitsuElement, CardJitsuElement] = {
    CardJitsuElement.FIRE: CardJitsuElement.SNOW,
    CardJitsuElement.SNOW: CardJitsuElement.WATER,
    CardJitsuElement.WATER: CardJitsuElement.FIRE,
}

_ALL_ELEMENTS: tuple[CardJitsuElement, ...] = (
    CardJitsuElement.FIRE,
    CardJitsuElement.WATER,
    CardJitsuElement.SNOW,
)

_ON_PLAYED: Final[frozenset[int]] = frozenset(
    {
        CardJitsuPowerId.REVERSE_VALUES,
        CardJitsuPowerId.WATER_TO_FIRE,
        CardJitsuPowerId.SNOW_TO_WATER,
        CardJitsuPowerId.FIRE_TO_SNOW,
    }
)
_CURRENT_ROUND: Final[frozenset[int]] = frozenset(
    {
        CardJitsuPowerId.DISCARD_SNOW,
        CardJitsuPowerId.DISCARD_WATER,
        CardJitsuPowerId.DISCARD_FIRE,
        CardJitsuPowerId.DISCARD_RED,
        CardJitsuPowerId.DISCARD_BLUE,
        CardJitsuPowerId.DISCARD_GREEN,
        CardJitsuPowerId.DISCARD_YELLOW,
        CardJitsuPowerId.DISCARD_ORANGE,
        CardJitsuPowerId.DISCARD_PURPLE,
        CardJitsuPowerId.WATER_TO_FIRE,
        CardJitsuPowerId.SNOW_TO_WATER,
        CardJitsuPowerId.FIRE_TO_SNOW,
    }
)
_AFFECTS_OWN: Final[frozenset[int]] = frozenset({CardJitsuPowerId.OWN_PLUS_TWO})
_DISCARD_ELEMENTS: Final[Mapping[int, CardJitsuElement]] = {
    CardJitsuPowerId.DISCARD_SNOW: CardJitsuElement.SNOW,
    CardJitsuPowerId.DISCARD_WATER: CardJitsuElement.WATER,
    CardJitsuPowerId.DISCARD_FIRE: CardJitsuElement.FIRE,
}
_DISCARD_COLORS: Final[Mapping[int, CardJitsuColor]] = {
    CardJitsuPowerId.DISCARD_RED: CardJitsuColor.RED,
    CardJitsuPowerId.DISCARD_BLUE: CardJitsuColor.BLUE,
    CardJitsuPowerId.DISCARD_GREEN: CardJitsuColor.GREEN,
    CardJitsuPowerId.DISCARD_YELLOW: CardJitsuColor.YELLOW,
    CardJitsuPowerId.DISCARD_ORANGE: CardJitsuColor.ORANGE,
    CardJitsuPowerId.DISCARD_PURPLE: CardJitsuColor.PURPLE,
}
_REPLACEMENTS: Final[Mapping[int, tuple[CardJitsuElement, CardJitsuElement]]] = {
    CardJitsuPowerId.WATER_TO_FIRE: (CardJitsuElement.WATER, CardJitsuElement.FIRE),
    CardJitsuPowerId.SNOW_TO_WATER: (CardJitsuElement.SNOW, CardJitsuElement.WATER),
    CardJitsuPowerId.FIRE_TO_SNOW: (CardJitsuElement.FIRE, CardJitsuElement.SNOW),
}
_POWER_LIMITERS: Final[Mapping[int, CardJitsuElement]] = {
    CardJitsuPowerId.BLOCK_SNOW: CardJitsuElement.SNOW,
    CardJitsuPowerId.BLOCK_FIRE: CardJitsuElement.FIRE,
    CardJitsuPowerId.BLOCK_WATER: CardJitsuElement.WATER,
}


@dataclass(frozen=True, slots=True)
class CardJitsuCardDef:
    """One catalog card (in-match starter set; live crumb SoR deferred)."""

    catalog_id: int
    element: CardJitsuElement
    value: int
    color: CardJitsuColor
    power_id: int = 0

    def wire_body(self) -> str:
        """``catalog|element|value|color|power`` body after instance id."""
        return (
            f"{self.catalog_id}|{self.element.value}|{self.value}|"
            f"{self.color.value}|{self.power_id}"
        )


def _normal(
    catalog_id: int,
    element: CardJitsuElement,
    value: int,
    color: CardJitsuColor,
) -> CardJitsuCardDef:
    return CardJitsuCardDef(catalog_id, element, value, color, 0)


def _power(
    catalog_id: int,
    element: CardJitsuElement,
    value: int,
    color: CardJitsuColor,
    power_id: CardJitsuPowerId,
) -> CardJitsuCardDef:
    return CardJitsuCardDef(catalog_id, element, value, color, int(power_id))


# Compact clean-room starter catalog: normals for bank wins + one card per power id.
CARD_JITSU_STARTER_CATALOG: tuple[CardJitsuCardDef, ...] = (
    _normal(1, CardJitsuElement.FIRE, 3, CardJitsuColor.BLUE),
    _normal(2, CardJitsuElement.FIRE, 5, CardJitsuColor.RED),
    _normal(3, CardJitsuElement.FIRE, 8, CardJitsuColor.GREEN),
    _normal(4, CardJitsuElement.FIRE, 10, CardJitsuColor.YELLOW),
    _normal(5, CardJitsuElement.WATER, 3, CardJitsuColor.BLUE),
    _normal(6, CardJitsuElement.WATER, 5, CardJitsuColor.RED),
    _normal(7, CardJitsuElement.WATER, 8, CardJitsuColor.ORANGE),
    _normal(8, CardJitsuElement.WATER, 10, CardJitsuColor.PURPLE),
    _normal(9, CardJitsuElement.SNOW, 3, CardJitsuColor.GREEN),
    _normal(10, CardJitsuElement.SNOW, 5, CardJitsuColor.YELLOW),
    _normal(11, CardJitsuElement.SNOW, 8, CardJitsuColor.ORANGE),
    _normal(12, CardJitsuElement.SNOW, 10, CardJitsuColor.PURPLE),
    _normal(13, CardJitsuElement.FIRE, 4, CardJitsuColor.ORANGE),
    _normal(14, CardJitsuElement.WATER, 4, CardJitsuColor.GREEN),
    _normal(15, CardJitsuElement.SNOW, 4, CardJitsuColor.BLUE),
    _normal(16, CardJitsuElement.FIRE, 6, CardJitsuColor.PURPLE),
    _normal(17, CardJitsuElement.WATER, 6, CardJitsuColor.YELLOW),
    _normal(18, CardJitsuElement.SNOW, 6, CardJitsuColor.RED),
    _normal(19, CardJitsuElement.FIRE, 7, CardJitsuColor.BLUE),
    _normal(20, CardJitsuElement.WATER, 7, CardJitsuColor.RED),
    _normal(21, CardJitsuElement.SNOW, 7, CardJitsuColor.GREEN),
    _normal(22, CardJitsuElement.FIRE, 9, CardJitsuColor.YELLOW),
    _normal(23, CardJitsuElement.WATER, 9, CardJitsuColor.BLUE),
    _normal(24, CardJitsuElement.SNOW, 9, CardJitsuColor.ORANGE),
    _power(101, CardJitsuElement.FIRE, 10, CardJitsuColor.YELLOW, CardJitsuPowerId.REVERSE_VALUES),
    _power(102, CardJitsuElement.SNOW, 12, CardJitsuColor.ORANGE, CardJitsuPowerId.OWN_PLUS_TWO),
    _power(
        103,
        CardJitsuElement.WATER,
        12,
        CardJitsuColor.YELLOW,
        CardJitsuPowerId.OPPONENT_MINUS_TWO,
    ),
    _power(104, CardJitsuElement.FIRE, 8, CardJitsuColor.RED, CardJitsuPowerId.DISCARD_SNOW),
    _power(105, CardJitsuElement.WATER, 8, CardJitsuColor.BLUE, CardJitsuPowerId.DISCARD_WATER),
    _power(106, CardJitsuElement.SNOW, 8, CardJitsuColor.GREEN, CardJitsuPowerId.DISCARD_FIRE),
    _power(107, CardJitsuElement.FIRE, 9, CardJitsuColor.RED, CardJitsuPowerId.DISCARD_RED),
    _power(108, CardJitsuElement.WATER, 9, CardJitsuColor.BLUE, CardJitsuPowerId.DISCARD_BLUE),
    _power(109, CardJitsuElement.SNOW, 9, CardJitsuColor.GREEN, CardJitsuPowerId.DISCARD_GREEN),
    _power(110, CardJitsuElement.FIRE, 11, CardJitsuColor.YELLOW, CardJitsuPowerId.DISCARD_YELLOW),
    _power(111, CardJitsuElement.WATER, 11, CardJitsuColor.ORANGE, CardJitsuPowerId.DISCARD_ORANGE),
    _power(112, CardJitsuElement.SNOW, 11, CardJitsuColor.PURPLE, CardJitsuPowerId.DISCARD_PURPLE),
    _power(113, CardJitsuElement.FIRE, 10, CardJitsuColor.BLUE, CardJitsuPowerId.BLOCK_SNOW),
    _power(114, CardJitsuElement.WATER, 10, CardJitsuColor.RED, CardJitsuPowerId.BLOCK_FIRE),
    _power(115, CardJitsuElement.SNOW, 10, CardJitsuColor.YELLOW, CardJitsuPowerId.BLOCK_WATER),
    _power(116, CardJitsuElement.WATER, 9, CardJitsuColor.BLUE, CardJitsuPowerId.WATER_TO_FIRE),
    _power(117, CardJitsuElement.SNOW, 9, CardJitsuColor.ORANGE, CardJitsuPowerId.SNOW_TO_WATER),
    _power(118, CardJitsuElement.FIRE, 9, CardJitsuColor.GREEN, CardJitsuPowerId.FIRE_TO_SNOW),
)

_CATALOG_BY_ID: Mapping[int, CardJitsuCardDef] = {
    card.catalog_id: card for card in CARD_JITSU_STARTER_CATALOG
}


def starter_deck_ids(*, copies: int = 1) -> list[int]:
    """Multiset of catalog ids used as each seat's undealt deck."""
    ids = [card.catalog_id for card in CARD_JITSU_STARTER_CATALOG]
    out: list[int] = []
    for _ in range(max(1, copies)):
        out.extend(ids)
    return out


def card_def(catalog_id: int) -> CardJitsuCardDef:
    try:
        return _CATALOG_BY_ID[catalog_id]
    except KeyError as exc:
        raise KeyError(f"unknown Card-Jitsu catalog id {catalog_id}") from exc


def dealt_card_wire(instance_id: int, definition: CardJitsuCardDef) -> str:
    """``instance|catalog|element|value|color|power`` deal token."""
    return f"{instance_id}|{definition.wire_body()}"


def parse_card_jitsu_move(
    move: str,
) -> (
    tuple[
        CardJitsuMoveKind,
        int | None,
        CardJitsuElement | None,
        int | None,
        CardJitsuColor | None,
    ]
    | None
):
    """Parse a Card-Jitsu move token.

    Accepted forms:
    - ``deal``
    - ``pick|<instance_id>`` (hand pick)
    - ``pick|<element>|<value>|<color>`` (legacy synthetic pick for tests /
      pre-deal clients; treated as an ephemeral off-hand card with ``power_id=0``)
    """
    text = move.strip().lower()
    if not text:
        return None
    if text == CardJitsuMoveKind.DEAL.value:
        return CardJitsuMoveKind.DEAL, None, None, None, None

    kind_token: str
    rest: str
    for sep in ("|", ",", " "):
        if sep in text:
            kind_token, _, rest = text.partition(sep)
            break
    else:
        return None

    try:
        kind = CardJitsuMoveKind(kind_token.strip())
    except ValueError:
        return None
    if kind is not CardJitsuMoveKind.PICK:
        return None

    parts = [p for p in rest.replace(",", "|").replace(" ", "|").split("|") if p]
    if len(parts) == 1:
        try:
            instance_id = int(parts[0])
        except ValueError:
            return None
        if instance_id < 1:
            return None
        return kind, instance_id, None, None, None
    if len(parts) != 3:
        return None
    try:
        element = CardJitsuElement(parts[0].strip())
        value = int(parts[1].strip())
        color = CardJitsuColor(parts[2].strip())
    except (ValueError, KeyError):
        return None
    if value < CARD_JITSU_MIN_VALUE or value > CARD_JITSU_MAX_VALUE:
        return None
    return kind, None, element, value, color


def round_winner_seat(
    first_element: CardJitsuElement,
    first_value: int,
    second_element: CardJitsuElement,
    second_value: int,
) -> int:
    """Return seat 0 / 1 / ``-1`` (tie) for one judged round."""
    if first_element != second_element:
        return 0 if _BEATS[first_element] == second_element else 1
    if first_value > second_value:
        return 0
    if second_value > first_value:
        return 1
    return -1


def _as_int(value: object, *, default: int | None = None) -> int:
    if isinstance(value, bool):
        raise TypeError("card_jitsu int field must not be bool")
    if isinstance(value, int):
        return value
    if isinstance(value, str):
        return int(value)
    if value is None and default is not None:
        return default
    raise TypeError(f"card_jitsu expected int, got {type(value)!r}")


def _as_won_card(raw: object) -> dict[str, object]:
    if not isinstance(raw, dict):
        raise TypeError("card_jitsu won card must be a dict")
    return {
        "element": str(raw["element"]),
        "value": _as_int(raw["value"]),
        "color": str(raw["color"]),
        "instance_id": _as_int(raw.get("instance_id"), default=0),
        "catalog_id": _as_int(raw.get("catalog_id"), default=0),
        "power_id": _as_int(raw.get("power_id"), default=0),
    }


def _banks_from_state(state: Mapping[str, object]) -> dict[int, list[dict[str, object]]]:
    raw = state["banks"]
    if not isinstance(raw, dict):
        raise TypeError("card_jitsu banks must be a dict")
    out: dict[int, list[dict[str, object]]] = {}
    for key, cards in raw.items():
        if not isinstance(cards, list):
            raise TypeError("card_jitsu bank seat must be a list")
        out[int(key)] = [_as_won_card(card) for card in cards]
    return out


def _hands_from_state(state: Mapping[str, object]) -> dict[int, dict[int, dict[str, object]]]:
    raw = state["hands"]
    if not isinstance(raw, dict):
        raise TypeError("card_jitsu hands must be a dict")
    out: dict[int, dict[int, dict[str, object]]] = {}
    for seat, hand in raw.items():
        if not isinstance(hand, dict):
            raise TypeError("card_jitsu hand must be a dict")
        seat_hand: dict[int, dict[str, object]] = {}
        for instance_key, card in hand.items():
            if not isinstance(card, dict):
                raise TypeError("card_jitsu hand card must be a dict")
            seat_hand[int(instance_key)] = dict(card)
        out[int(seat)] = seat_hand
    return out


def _decks_from_state(state: Mapping[str, object]) -> dict[int, list[int]]:
    raw = state["decks"]
    if not isinstance(raw, dict):
        raise TypeError("card_jitsu decks must be a dict")
    out: dict[int, list[int]] = {}
    for seat, deck in raw.items():
        if not isinstance(deck, list):
            raise TypeError("card_jitsu deck must be a list")
        out[int(seat)] = [int(card_id) for card_id in deck]
    return out


def _powers_from_state(state: Mapping[str, object]) -> dict[int, dict[str, object]]:
    raw = state.get("powers", {})
    if not isinstance(raw, dict):
        raise TypeError("card_jitsu powers must be a dict")
    out: dict[int, dict[str, object]] = {}
    for power_key, payload in raw.items():
        if not isinstance(payload, dict):
            raise TypeError("card_jitsu power payload must be a dict")
        out[int(power_key)] = dict(payload)
    return out


def check_same_element_win(
    cards: Sequence[Mapping[str, object]],
) -> tuple[CardJitsuWinPattern, tuple[Mapping[str, object], ...]] | None:
    """Three same-element cards with distinct colors → winning set."""
    by_element: dict[str, list[Mapping[str, object]]] = {
        element.value: [] for element in _ALL_ELEMENTS
    }
    for card in cards:
        element = str(card["element"])
        color = str(card["color"])
        bucket = by_element.get(element)
        if bucket is None:
            continue
        if color in {str(existing["color"]) for existing in bucket}:
            continue
        bucket.append(card)
        if len(bucket) >= CARD_JITSU_BANK_TARGET:
            return CardJitsuWinPattern.SAME_ELEMENT, tuple(bucket[:CARD_JITSU_BANK_TARGET])
    return None


def check_mixed_element_win(
    cards: Sequence[Mapping[str, object]],
) -> tuple[CardJitsuWinPattern, tuple[Mapping[str, object], ...]] | None:
    """One fire + one water + one snow with distinct colors → winning set."""
    chosen: dict[str, Mapping[str, object] | None] = {
        element.value: None for element in _ALL_ELEMENTS
    }
    used_colors: set[str] = set()
    for card in cards:
        element = str(card["element"])
        color = str(card["color"])
        if element not in chosen:
            continue
        if chosen[element] is not None:
            continue
        if color in used_colors:
            continue
        chosen[element] = card
        used_colors.add(color)
    if any(value is None for value in chosen.values()):
        return None
    return (
        CardJitsuWinPattern.MIXED_ELEMENTS,
        tuple(card for card in chosen.values() if card is not None),
    )


def evaluate_bank_win(
    cards: Sequence[Mapping[str, object]],
) -> tuple[CardJitsuWinPattern, tuple[Mapping[str, object], ...]] | None:
    """Return the first satisfied win pattern for a seat's color bank."""
    same = check_same_element_win(cards)
    if same is not None:
        return same
    return check_mixed_element_win(cards)


def _scores_for_outcome(
    *,
    outcome: CardJitsuOutcome,
    winner_seat: int | None,
    seat_count: int,
) -> dict[int, int]:
    if outcome is CardJitsuOutcome.DRAW:
        return {i: CARD_JITSU_DRAW_SCORE for i in range(seat_count)}
    if outcome is CardJitsuOutcome.WIN and winner_seat is not None:
        return {
            i: (CARD_JITSU_WIN_SCORE if i == winner_seat else CARD_JITSU_LOSS_SCORE)
            for i in range(seat_count)
        }
    return {i: 0 for i in range(seat_count)}


def _bank_counts(banks: Mapping[int, Sequence[object]]) -> dict[int, int]:
    return {seat: len(cards) for seat, cards in banks.items()}


def _hand_card_from_def(
    *,
    instance_id: int,
    definition: CardJitsuCardDef,
    player: int,
    opponent: int,
) -> dict[str, object]:
    return {
        "instance_id": instance_id,
        "catalog_id": definition.catalog_id,
        "element": definition.element.value,
        "value": definition.value,
        "color": definition.color.value,
        "power_id": definition.power_id,
        "player": player,
        "opponent": opponent,
    }


def _combat_copy(card: Mapping[str, object]) -> dict[str, object]:
    return {
        "instance_id": _as_int(card["instance_id"]),
        "catalog_id": _as_int(card["catalog_id"]),
        "element": str(card["element"]),
        "value": _as_int(card["value"]),
        "color": str(card["color"]),
        "power_id": _as_int(card["power_id"]),
        "player": _as_int(card["player"]),
        "opponent": _as_int(card["opponent"]),
    }


def _adjust_card_values(
    first: dict[str, object],
    second: dict[str, object],
    powers: Mapping[int, Mapping[str, object]],
) -> None:
    for power_id, power_card in powers.items():
        if power_id == CardJitsuPowerId.REVERSE_VALUES:
            if first["element"] == second["element"]:
                first["value"], second["value"] = second["value"], first["value"]
        elif power_id == CardJitsuPowerId.OWN_PLUS_TWO:
            owner = _as_int(power_card["player"])
            target = first if owner == 0 else second
            target["value"] = _as_int(target["value"]) + 2
        elif power_id == CardJitsuPowerId.OPPONENT_MINUS_TWO:
            owner = _as_int(power_card["player"])
            target = second if owner == 0 else first
            target["value"] = _as_int(target["value"]) - 2


def _replace_elements(
    power_id: int,
    first: dict[str, object],
    second: dict[str, object],
) -> None:
    original, replace = _REPLACEMENTS[power_id]
    if first["element"] == original.value:
        first["element"] = replace.value
    if second["element"] == original.value:
        second["element"] = replace.value


def _discard_from_bank(
    banks: dict[int, list[dict[str, object]]],
    *,
    opponent_seat: int,
    power_id: int,
) -> list[int]:
    discarded: list[int] = []
    opponent_bank = banks[opponent_seat]
    if power_id in _DISCARD_ELEMENTS:
        element = _DISCARD_ELEMENTS[power_id].value
        for index in range(len(opponent_bank) - 1, -1, -1):
            if str(opponent_bank[index]["element"]) == element:
                removed = opponent_bank.pop(index)
                discarded.append(_as_int(removed.get("instance_id"), default=0))
                break
        return discarded
    if power_id in _DISCARD_COLORS:
        color = _DISCARD_COLORS[power_id].value
        for index, card in enumerate(opponent_bank):
            if str(card["color"]) == color:
                removed = opponent_bank.pop(index)
                discarded.append(_as_int(removed.get("instance_id"), default=0))
                break
    return discarded


def _seat_has_playable_card(
    hand: Mapping[int, Mapping[str, object]],
    *,
    blocked_element: str | None,
) -> bool:
    if blocked_element is None:
        return True
    return any(str(card["element"]) != blocked_element for card in hand.values())


def _blocked_element_for_seat(
    powers: Mapping[int, Mapping[str, object]],
    seat_index: int,
) -> str | None:
    for power_id, power_card in powers.items():
        if power_id not in _POWER_LIMITERS:
            continue
        if _as_int(power_card["opponent"]) != seat_index:
            continue
        return _POWER_LIMITERS[power_id].value
    return None


@dataclass
class CardJitsuMatchRules:
    """Card-Jitsu mat rules: deal → hand pick → power → RPS → color-bank win."""

    rules_key: MatchRulesKey = MatchRulesKey.CARD_JITSU
    seed: int | None = None
    deck_copies: int = 1
    _rng: random.Random = field(init=False, repr=False)

    def __post_init__(self) -> None:
        self._rng = random.Random(self.seed)

    def initial_state(self, seat_count: int) -> MutableMapping[str, object]:
        if seat_count != 2:
            raise ValueError("Card-Jitsu requires exactly 2 seats")
        return {
            "banks": {0: [], 1: []},
            "hands": {0: {}, 1: {}},
            "decks": {
                0: starter_deck_ids(copies=self.deck_copies),
                1: starter_deck_ids(copies=self.deck_copies),
            },
            "chosen": {0: None, 1: None},
            "powers": {},
            "next_instance_id": 1,
            "finished": False,
            "winner_seat": None,
            "outcome": CardJitsuOutcome.ONGOING.value,
            "win_pattern": None,
            "last_judge": None,
            "deal_count": 0,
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
        if seat_index not in (0, 1):
            return MatchInputResult(
                accepted=False,
                reason=MatchFailureKind.INVALID_MOVE,
            )

        parsed = parse_card_jitsu_move(move)
        if parsed is None:
            return MatchInputResult(
                accepted=False,
                reason=MatchFailureKind.INVALID_MOVE,
            )
        kind, instance_id, element, value, color = parsed
        banks = _banks_from_state(state)

        if kind is CardJitsuMoveKind.DEAL:
            return self._apply_deal(state, seat_index=seat_index, banks=banks)

        assert kind is CardJitsuMoveKind.PICK
        return self._apply_pick(
            state,
            seat_index=seat_index,
            banks=banks,
            instance_id=instance_id,
            element=element,
            value=value,
            color=color,
        )

    def _apply_deal(
        self,
        state: MutableMapping[str, object],
        *,
        seat_index: int,
        banks: dict[int, list[dict[str, object]]],
    ) -> MatchInputResult:
        hands = _hands_from_state(state)
        decks = _decks_from_state(state)
        hand = hands[seat_index]
        deck = decks[seat_index]
        need = CARD_JITSU_HAND_SIZE - len(hand)
        dealt_strings: list[str] = []
        if need > 0 and deck:
            take = min(need, len(deck))
            # Sample without replacement from remaining deck ids.
            chosen_indexes = sorted(self._rng.sample(range(len(deck)), take), reverse=True)
            drawn: list[int] = []
            for index in chosen_indexes:
                drawn.append(deck.pop(index))
            drawn.reverse()
            next_id = _as_int(state.get("next_instance_id"), default=1)
            opponent = 1 - seat_index
            for catalog_id in drawn:
                definition = card_def(catalog_id)
                card = _hand_card_from_def(
                    instance_id=next_id,
                    definition=definition,
                    player=seat_index,
                    opponent=opponent,
                )
                hand[next_id] = card
                dealt_strings.append(dealt_card_wire(next_id, definition))
                next_id += 1
            state["next_instance_id"] = next_id
        hands[seat_index] = hand
        decks[seat_index] = deck
        state["hands"] = hands
        state["decks"] = decks
        raw_deals = state.get("deal_count", 0)
        prior = raw_deals if isinstance(raw_deals, int) else 0
        state["deal_count"] = prior + 1
        return MatchInputResult(
            accepted=True,
            finished=False,
            state_payload=self.wire_state(state),
            move_args=(seat_index, CardJitsuMoveKind.DEAL.value, *dealt_strings),
            scores=_bank_counts(banks),
        )

    def _apply_pick(
        self,
        state: MutableMapping[str, object],
        *,
        seat_index: int,
        banks: dict[int, list[dict[str, object]]],
        instance_id: int | None,
        element: CardJitsuElement | None,
        value: int | None,
        color: CardJitsuColor | None,
    ) -> MatchInputResult:
        hands = _hands_from_state(state)
        powers = _powers_from_state(state)
        chosen_raw = state["chosen"]
        if not isinstance(chosen_raw, dict):
            raise TypeError("card_jitsu chosen must be a dict")
        if chosen_raw.get(seat_index) is not None:
            return MatchInputResult(
                accepted=False,
                reason=MatchFailureKind.INVALID_MOVE,
            )

        blocked = _blocked_element_for_seat(powers, seat_index)
        hand = hands[seat_index]

        if instance_id is not None:
            if instance_id not in hand:
                return MatchInputResult(
                    accepted=False,
                    reason=MatchFailureKind.INVALID_MOVE,
                )
            if not _seat_has_playable_card(hand, blocked_element=blocked):
                # No legal cards under active block → opponent wins (wiki/Houdini).
                return self._finish_block_forfeit(
                    state,
                    blocked_seat=seat_index,
                    banks=banks,
                )
            pick = dict(hand[instance_id])
            if blocked is not None and str(pick["element"]) == blocked:
                return MatchInputResult(
                    accepted=False,
                    reason=MatchFailureKind.INVALID_MOVE,
                )
            del hand[instance_id]
            hands[seat_index] = hand
            state["hands"] = hands
            pick_token: object = instance_id
        else:
            assert element is not None and value is not None and color is not None
            if blocked is not None and element.value == blocked:
                return MatchInputResult(
                    accepted=False,
                    reason=MatchFailureKind.INVALID_MOVE,
                )
            next_id = _as_int(state.get("next_instance_id"), default=1)
            pick = {
                "instance_id": next_id,
                "catalog_id": 0,
                "element": element.value,
                "value": value,
                "color": color.value,
                "power_id": 0,
                "player": seat_index,
                "opponent": 1 - seat_index,
            }
            state["next_instance_id"] = next_id + 1
            pick_token = (
                f"{CardJitsuMoveKind.PICK.value}|{element.value}|{value}|{color.value}"
            )

        chosen_raw[seat_index] = pick
        state["chosen"] = chosen_raw
        other = 1 - seat_index
        other_pick = chosen_raw.get(other)
        primary_args: tuple[object, ...]
        if isinstance(pick_token, int):
            primary_args = (seat_index, CardJitsuMoveKind.PICK.value, pick_token)
        else:
            primary_args = (seat_index, pick_token)

        if other_pick is None:
            return MatchInputResult(
                accepted=True,
                finished=False,
                state_payload=self.wire_state(state),
                move_args=primary_args,
                scores=_bank_counts(banks),
            )

        if not isinstance(other_pick, dict):
            raise TypeError("card_jitsu chosen pick must be a dict")
        return self._resolve_round(
            state,
            seat_index=seat_index,
            banks=banks,
            primary_args=primary_args,
        )

    def _resolve_round(
        self,
        state: MutableMapping[str, object],
        *,
        seat_index: int,
        banks: dict[int, list[dict[str, object]]],
        primary_args: tuple[object, ...],
    ) -> MatchInputResult:
        chosen_raw = state["chosen"]
        if not isinstance(chosen_raw, dict):
            raise TypeError("card_jitsu chosen must be a dict")
        first_src = chosen_raw[0]
        second_src = chosen_raw[1]
        if not isinstance(first_src, dict) or not isinstance(second_src, dict):
            raise TypeError("card_jitsu chosen picks must be dicts")

        first = _combat_copy(first_src)
        second = _combat_copy(second_src)
        powers = _powers_from_state(state)
        _adjust_card_values(first, second, powers)
        state["powers"] = {}
        follow_ups: list[tuple[object, ...]] = []
        discards: list[int] = []

        # On-played effects (element replace current; reverse arms next round).
        for ninja_seat, played in ((0, first_src), (1, second_src)):
            power_id = _as_int(played["power_id"])
            if power_id <= 0 or power_id not in _ON_PLAYED:
                continue
            on_current = power_id in _CURRENT_ROUND
            if not on_current:
                state_powers = _powers_from_state(state)
                state_powers[power_id] = dict(played)
                state["powers"] = state_powers
            else:
                _replace_elements(power_id, first, second)
            follow_ups.append(
                (
                    ninja_seat,
                    CardJitsuMoveKind.POWER.value,
                    1 - ninja_seat,
                    power_id,
                )
            )

        winner = round_winner_seat(
            CardJitsuElement(str(first["element"])),
            _as_int(first["value"]),
            CardJitsuElement(str(second["element"])),
            _as_int(second["value"]),
        )
        state["last_judge"] = winner

        # On-scored effects for the round winner only.
        if winner in (0, 1):
            winner_src = first_src if winner == 0 else second_src
            power_id = _as_int(winner_src["power_id"])
            if power_id > 0 and power_id not in _ON_PLAYED:
                opponent_seat = 1 - winner
                on_current = power_id in _CURRENT_ROUND
                if on_current:
                    discards = _discard_from_bank(
                        banks,
                        opponent_seat=opponent_seat,
                        power_id=power_id,
                    )
                    state["banks"] = banks
                else:
                    state_powers = _powers_from_state(state)
                    state_powers[power_id] = dict(winner_src)
                    state["powers"] = state_powers
                if power_id in _AFFECTS_OWN:
                    sender, recipient = winner, winner
                else:
                    sender, recipient = winner, opponent_seat
                follow_ups.append(
                    (
                        sender,
                        CardJitsuMoveKind.POWER.value,
                        recipient,
                        power_id,
                        *discards,
                    )
                )

            # Bank original catalog element/color (not combat mutations).
            banks[winner].append(_as_won_card(winner_src))
            state["banks"] = banks

        state["chosen"] = {0: None, 1: None}
        follow_ups.append(
            (seat_index, CardJitsuMoveKind.JUDGE.value, winner),
        )

        seat_wins: dict[int, tuple[CardJitsuWinPattern, tuple[Mapping[str, object], ...]]] = {}
        for seat, cards in banks.items():
            evaluated = evaluate_bank_win(cards)
            if evaluated is not None:
                seat_wins[seat] = evaluated

        if len(seat_wins) == 2:
            state["finished"] = True
            state["winner_seat"] = None
            state["outcome"] = CardJitsuOutcome.DRAW.value
            state["win_pattern"] = None
            scores = _scores_for_outcome(
                outcome=CardJitsuOutcome.DRAW,
                winner_seat=None,
                seat_count=2,
            )
            # Replace judge follow-up with draw token.
            follow_ups[-1] = (seat_index, CardJitsuMoveKind.JUDGE.value, -1)
            return MatchInputResult(
                accepted=True,
                finished=True,
                state_payload=self.wire_state(state),
                move_args=primary_args,
                follow_up_moves=tuple(follow_ups),
                scores=scores,
            )

        if len(seat_wins) == 1:
            win_seat, (pattern, _set) = next(iter(seat_wins.items()))
            state["finished"] = True
            state["winner_seat"] = win_seat
            state["outcome"] = CardJitsuOutcome.WIN.value
            state["win_pattern"] = pattern.value
            scores = _scores_for_outcome(
                outcome=CardJitsuOutcome.WIN,
                winner_seat=win_seat,
                seat_count=2,
            )
            follow_ups[-1] = (seat_index, CardJitsuMoveKind.JUDGE.value, win_seat)
            return MatchInputResult(
                accepted=True,
                finished=True,
                state_payload=self.wire_state(state),
                move_args=primary_args,
                follow_up_moves=tuple(follow_ups),
                scores=scores,
            )

        # Power-limiter: active block + no non-blocked card in hand → lose
        # (empty hand under a limiter also loses — Houdini ``has_cards_to_play``).
        hands = _hands_from_state(state)
        armed = _powers_from_state(state)
        for check_seat in (0, 1):
            blocked = _blocked_element_for_seat(armed, check_seat)
            if blocked is None:
                continue
            if _seat_has_playable_card(hands[check_seat], blocked_element=blocked):
                continue
            win_seat = 1 - check_seat
            state["finished"] = True
            state["winner_seat"] = win_seat
            state["outcome"] = CardJitsuOutcome.WIN.value
            state["win_pattern"] = None
            scores = _scores_for_outcome(
                outcome=CardJitsuOutcome.WIN,
                winner_seat=win_seat,
                seat_count=2,
            )
            follow_ups[-1] = (seat_index, CardJitsuMoveKind.JUDGE.value, win_seat)
            return MatchInputResult(
                accepted=True,
                finished=True,
                state_payload=self.wire_state(state),
                move_args=primary_args,
                follow_up_moves=tuple(follow_ups),
                scores=scores,
            )

        return MatchInputResult(
            accepted=True,
            finished=False,
            state_payload=self.wire_state(state),
            move_args=primary_args,
            follow_up_moves=tuple(follow_ups),
            scores=_bank_counts(banks),
        )

    def _finish_block_forfeit(
        self,
        state: MutableMapping[str, object],
        *,
        blocked_seat: int,
        banks: dict[int, list[dict[str, object]]],
    ) -> MatchInputResult:
        del banks
        win_seat = 1 - blocked_seat
        state["finished"] = True
        state["winner_seat"] = win_seat
        state["outcome"] = CardJitsuOutcome.WIN.value
        state["win_pattern"] = None
        state["chosen"] = {0: None, 1: None}
        scores = _scores_for_outcome(
            outcome=CardJitsuOutcome.WIN,
            winner_seat=win_seat,
            seat_count=2,
        )
        return MatchInputResult(
            accepted=True,
            finished=True,
            state_payload=self.wire_state(state),
            move_args=(blocked_seat, CardJitsuMoveKind.JUDGE.value, win_seat),
            scores=scores,
        )

    def forfeit(
        self,
        state: MutableMapping[str, object],
        *,
        seat_index: int,
        penguin_id: int,
    ) -> MatchInputResult:
        del penguin_id
        winner = 1 - seat_index if seat_index in (0, 1) else None
        state["finished"] = True
        state["winner_seat"] = winner
        state["outcome"] = CardJitsuOutcome.WIN.value
        state["win_pattern"] = None
        state["chosen"] = {0: None, 1: None}
        scores = _scores_for_outcome(
            outcome=CardJitsuOutcome.WIN,
            winner_seat=winner,
            seat_count=2,
        )
        scores[seat_index] = 0
        return MatchInputResult(
            accepted=True,
            finished=True,
            state_payload=self.wire_state(state),
            move_args=(seat_index, 0),
            scores=scores,
        )

    def wire_state(self, state: Mapping[str, object]) -> tuple[object, ...]:
        """``(bank0, bank1, last_judge_or_-1, winner_or_-1, win_pattern_or_-, hand0, hand1)``."""
        banks = _banks_from_state(state)
        hands = _hands_from_state(state)
        last = state.get("last_judge")
        winner = state.get("winner_seat")
        pattern = state.get("win_pattern")
        last_token: object = int(last) if isinstance(last, int) else -1
        winner_token: object = int(winner) if isinstance(winner, int) else -1
        pattern_token: object = str(pattern) if isinstance(pattern, str) else "-"
        return (
            len(banks.get(0, ())),
            len(banks.get(1, ())),
            last_token,
            winner_token,
            pattern_token,
            len(hands.get(0, {})),
            len(hands.get(1, {})),
        )


__all__ = [
    "CARD_JITSU_BANK_TARGET",
    "CARD_JITSU_DRAW_SCORE",
    "CARD_JITSU_HAND_SIZE",
    "CARD_JITSU_LOSS_SCORE",
    "CARD_JITSU_MAX_VALUE",
    "CARD_JITSU_MIN_VALUE",
    "CARD_JITSU_STARTER_CATALOG",
    "CARD_JITSU_WIN_ROUNDS",
    "CARD_JITSU_WIN_SCORE",
    "CardJitsuCardDef",
    "CardJitsuMatchRules",
    "card_def",
    "check_mixed_element_win",
    "check_same_element_win",
    "dealt_card_wire",
    "evaluate_bank_win",
    "parse_card_jitsu_move",
    "round_winner_seat",
    "starter_deck_ids",
]
