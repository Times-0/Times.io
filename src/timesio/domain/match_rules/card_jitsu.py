"""Card-Jitsu mat :class:`~timesio.domain.match.MatchRules`.

Clean-room authoritative two-seat mat rules. Behavior oracle (locked order):
Club Penguin wiki + Timeline session semantics as primary; MIT Houdini
``CardJitsuLogic`` elemental RPS as secondary confirmation. No GPL Timeline
source is copied here.

Round judge: fire beats snow, snow beats water, water beats fire; same
element → higher value wins; equal value → tie (no bank gain).

Match win (color banks): a seat wins by collecting either three cards of
one element with distinct colors, or one fire + one water + one snow with
distinct colors. Simultaneous bank completion → draw. Power-card engines,
full crumb deal catalogs, and Fire/Water variants stay deferred — picks
carry ``element|value|color`` so the shared match XT loop can exercise
real win conditions without a live card SoR.

Settle scores match Find Four magnitudes for :class:`~timesio.domain.match.MatchSettler`
(÷10): win 100 → 10 coins, draw/loss 50 → 5 coins.
"""

from __future__ import annotations

from collections.abc import Mapping, MutableMapping, Sequence
from dataclasses import dataclass

from timesio.domain.match import MatchInputResult
from timesio.enums import (
    CardJitsuColor,
    CardJitsuElement,
    CardJitsuMoveKind,
    CardJitsuOutcome,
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


def parse_card_jitsu_move(
    move: str,
) -> tuple[CardJitsuMoveKind, CardJitsuElement | None, int | None, CardJitsuColor | None] | None:
    """Parse a Card-Jitsu move token.

    Accepted forms:
    - ``deal`` (acknowledge deal; full crumb hand XT stays deferred)
    - ``pick|<element>|<value>|<color>`` (``pick|f|5|b``, …)
    - ``pick,<element>,<value>,<color>`` / space-separated
    """
    text = move.strip().lower()
    if not text:
        return None
    if text == CardJitsuMoveKind.DEAL.value:
        return CardJitsuMoveKind.DEAL, None, None, None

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
    return kind, element, value, color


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


def _as_won_card(raw: object) -> dict[str, object]:
    if not isinstance(raw, dict):
        raise TypeError("card_jitsu won card must be a dict")
    return {
        "element": str(raw["element"]),
        "value": int(raw["value"]),
        "color": str(raw["color"]),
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


@dataclass
class CardJitsuMatchRules:
    """Card-Jitsu mat rules: simultaneous pick → RPS judge → color-bank win."""

    rules_key: MatchRulesKey = MatchRulesKey.CARD_JITSU

    def initial_state(self, seat_count: int) -> MutableMapping[str, object]:
        if seat_count != 2:
            raise ValueError("Card-Jitsu requires exactly 2 seats")
        return {
            "banks": {0: [], 1: []},
            "chosen": {0: None, 1: None},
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
        kind, element, value, color = parsed

        banks = _banks_from_state(state)

        if kind is CardJitsuMoveKind.DEAL:
            raw_deals = state.get("deal_count", 0)
            prior = raw_deals if isinstance(raw_deals, int) else 0
            state["deal_count"] = prior + 1
            return MatchInputResult(
                accepted=True,
                finished=False,
                state_payload=self.wire_state(state),
                move_args=(seat_index, CardJitsuMoveKind.DEAL.value),
                scores=_bank_counts(banks),
            )

        assert element is not None and value is not None and color is not None
        chosen_raw = state["chosen"]
        if not isinstance(chosen_raw, dict):
            raise TypeError("card_jitsu chosen must be a dict")
        if chosen_raw.get(seat_index) is not None:
            return MatchInputResult(
                accepted=False,
                reason=MatchFailureKind.INVALID_MOVE,
            )

        pick = {"element": element.value, "value": value, "color": color.value}
        chosen_raw[seat_index] = pick
        state["chosen"] = chosen_raw

        other = 1 - seat_index
        other_pick = chosen_raw.get(other)
        pick_token = (
            f"{CardJitsuMoveKind.PICK.value}|{element.value}|{value}|{color.value}"
        )
        if other_pick is None:
            return MatchInputResult(
                accepted=True,
                finished=False,
                state_payload=self.wire_state(state),
                move_args=(seat_index, pick_token),
                scores=_bank_counts(banks),
            )

        if not isinstance(other_pick, dict):
            raise TypeError("card_jitsu chosen pick must be a dict")
        first = chosen_raw[0]
        second = chosen_raw[1]
        if not isinstance(first, dict) or not isinstance(second, dict):
            raise TypeError("card_jitsu chosen picks must be dicts")

        winner = round_winner_seat(
            CardJitsuElement(str(first["element"])),
            int(first["value"]),
            CardJitsuElement(str(second["element"])),
            int(second["value"]),
        )
        state["last_judge"] = winner

        if winner in (0, 1):
            won_pick = first if winner == 0 else second
            banks[winner].append(_as_won_card(won_pick))
            state["banks"] = banks

        # Clear picks for next round.
        state["chosen"] = {0: None, 1: None}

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
            return MatchInputResult(
                accepted=True,
                finished=True,
                state_payload=self.wire_state(state),
                move_args=(seat_index, f"{CardJitsuMoveKind.JUDGE.value}|-1"),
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
            return MatchInputResult(
                accepted=True,
                finished=True,
                state_payload=self.wire_state(state),
                move_args=(seat_index, f"{CardJitsuMoveKind.JUDGE.value}|{win_seat}"),
                scores=scores,
            )

        return MatchInputResult(
            accepted=True,
            finished=False,
            state_payload=self.wire_state(state),
            move_args=(seat_index, f"{CardJitsuMoveKind.JUDGE.value}|{winner}"),
            scores=_bank_counts(banks),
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
        """``(bank0, bank1, last_judge_or_-1, winner_or_-1, win_pattern_or_-)``."""
        banks = _banks_from_state(state)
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
        )


__all__ = [
    "CARD_JITSU_BANK_TARGET",
    "CARD_JITSU_DRAW_SCORE",
    "CARD_JITSU_LOSS_SCORE",
    "CARD_JITSU_MAX_VALUE",
    "CARD_JITSU_MIN_VALUE",
    "CARD_JITSU_WIN_ROUNDS",
    "CARD_JITSU_WIN_SCORE",
    "CardJitsuMatchRules",
    "check_mixed_element_win",
    "check_same_element_win",
    "evaluate_bank_win",
    "parse_card_jitsu_move",
    "round_winner_seat",
]
