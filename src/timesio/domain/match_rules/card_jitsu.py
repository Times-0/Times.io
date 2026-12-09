"""Card-Jitsu mat :class:`~timesio.domain.match.MatchRules` stub.

Clean-room thin rules for two-seat mats. Behavior oracle: Club Penguin Protocol
wiki + MIT Houdini ``CardJitsuLogic`` elemental RPS (fire beats snow, snow
beats water, water beats fire; same element → higher value wins). Full hand
deal / power-card / color-bank engines stay deferred — this stub accepts
``pick|<element>|<value>`` (and optional ``deal`` no-op) move tokens so the
shared match XT loop can exercise Card-Jitsu seats.

Settle scores match Find Four magnitudes for :class:`~timesio.domain.match.MatchSettler`
(÷10): win 100 → 10 coins, draw/loss 50 → 5 coins.
"""

from __future__ import annotations

from collections.abc import Mapping, MutableMapping
from dataclasses import dataclass

from timesio.domain.match import MatchInputResult
from timesio.enums import (
    CardJitsuElement,
    CardJitsuMoveKind,
    CardJitsuOutcome,
    MatchFailureKind,
    MatchRulesKey,
)

CARD_JITSU_WIN_ROUNDS = 3
CARD_JITSU_WIN_SCORE = 100
CARD_JITSU_LOSS_SCORE = 50
CARD_JITSU_DRAW_SCORE = 50
CARD_JITSU_MAX_VALUE = 12

# Element beats the listed element (Houdini RuleSet shape).
_BEATS: Mapping[CardJitsuElement, CardJitsuElement] = {
    CardJitsuElement.FIRE: CardJitsuElement.SNOW,
    CardJitsuElement.SNOW: CardJitsuElement.WATER,
    CardJitsuElement.WATER: CardJitsuElement.FIRE,
}


def parse_card_jitsu_move(
    move: str,
) -> tuple[CardJitsuMoveKind, CardJitsuElement | None, int | None] | None:
    """Parse a Card-Jitsu move token.

    Accepted forms:
    - ``deal`` (stub no-op; full deal XT stays deferred)
    - ``pick|<element>|<value>`` (``pick|f|5``, ``pick|w|2``, …)
    - ``pick,<element>,<value>`` / ``pick <element> <value>``
    """
    text = move.strip().lower()
    if not text:
        return None
    if text == CardJitsuMoveKind.DEAL.value:
        return CardJitsuMoveKind.DEAL, None, None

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
    if len(parts) != 2:
        return None
    try:
        element = CardJitsuElement(parts[0].strip())
        value = int(parts[1].strip())
    except (ValueError, KeyError):
        return None
    if value < 1 or value > CARD_JITSU_MAX_VALUE:
        return None
    return kind, element, value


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


def _bank_counts(state: Mapping[str, object]) -> dict[int, int]:
    raw = state["bank"]
    if not isinstance(raw, dict):
        raise TypeError("card_jitsu bank must be a dict")
    return {int(k): int(v) for k, v in raw.items()}


@dataclass
class CardJitsuMatchRules:
    """Thin Card-Jitsu mat rules: simultaneous pick → judge → first to N wins."""

    rules_key: MatchRulesKey = MatchRulesKey.CARD_JITSU
    win_rounds: int = CARD_JITSU_WIN_ROUNDS

    def initial_state(self, seat_count: int) -> MutableMapping[str, object]:
        if seat_count != 2:
            raise ValueError("Card-Jitsu requires exactly 2 seats")
        return {
            "bank": {0: 0, 1: 0},
            "chosen": {0: None, 1: None},
            "finished": False,
            "winner_seat": None,
            "outcome": CardJitsuOutcome.ONGOING.value,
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
        kind, element, value = parsed

        if kind is CardJitsuMoveKind.DEAL:
            # Stub: acknowledge deal without inventing a card catalog.
            raw_deals = state.get("deal_count", 0)
            prior = raw_deals if isinstance(raw_deals, int) else 0
            state["deal_count"] = prior + 1
            return MatchInputResult(
                accepted=True,
                finished=False,
                state_payload=self.wire_state(state),
                move_args=(seat_index, CardJitsuMoveKind.DEAL.value),
                scores=_bank_counts(state),
            )

        assert element is not None and value is not None
        chosen_raw = state["chosen"]
        if not isinstance(chosen_raw, dict):
            raise TypeError("card_jitsu chosen must be a dict")
        if chosen_raw.get(seat_index) is not None:
            return MatchInputResult(
                accepted=False,
                reason=MatchFailureKind.INVALID_MOVE,
            )

        chosen_raw[seat_index] = {"element": element.value, "value": value}
        state["chosen"] = chosen_raw

        other = 1 - seat_index
        other_pick = chosen_raw.get(other)
        if other_pick is None:
            return MatchInputResult(
                accepted=True,
                finished=False,
                state_payload=self.wire_state(state),
                move_args=(seat_index, f"{CardJitsuMoveKind.PICK.value}|{element.value}|{value}"),
                scores=_bank_counts(state),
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
        bank = _bank_counts(state)
        if winner in (0, 1):
            bank[winner] = bank[winner] + 1
            state["bank"] = bank

        # Clear picks for next round.
        state["chosen"] = {0: None, 1: None}

        if winner in (0, 1) and bank[winner] >= self.win_rounds:
            state["finished"] = True
            state["winner_seat"] = winner
            state["outcome"] = CardJitsuOutcome.WIN.value
            scores = _scores_for_outcome(
                outcome=CardJitsuOutcome.WIN,
                winner_seat=winner,
                seat_count=2,
            )
            return MatchInputResult(
                accepted=True,
                finished=True,
                state_payload=self.wire_state(state),
                move_args=(seat_index, f"{CardJitsuMoveKind.JUDGE.value}|{winner}"),
                scores=scores,
            )

        return MatchInputResult(
            accepted=True,
            finished=False,
            state_payload=self.wire_state(state),
            move_args=(seat_index, f"{CardJitsuMoveKind.JUDGE.value}|{winner}"),
            scores=bank,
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
        """``(bank0, bank1, last_judge_or_-1, winner_or_-1)``."""
        bank = _bank_counts(state)
        last = state.get("last_judge")
        winner = state.get("winner_seat")
        last_token: object = int(last) if isinstance(last, int) else -1
        winner_token: object = int(winner) if isinstance(winner, int) else -1
        return (bank.get(0, 0), bank.get(1, 0), last_token, winner_token)


__all__ = [
    "CARD_JITSU_DRAW_SCORE",
    "CARD_JITSU_LOSS_SCORE",
    "CARD_JITSU_MAX_VALUE",
    "CARD_JITSU_WIN_ROUNDS",
    "CARD_JITSU_WIN_SCORE",
    "CardJitsuMatchRules",
    "parse_card_jitsu_move",
    "round_winner_seat",
]
