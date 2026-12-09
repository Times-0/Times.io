"""Card-Jitsu Water :class:`~timesio.domain.match.MatchRules` entry stub.

Clean-room thin binding for Water Sensei / Dojo Water mats. Behavior oracle:
Timeline + Club Penguin wiki (Water Sensei room ``954``, arena ``995``, Dojo
Water ``816``) primary; MIT Houdini secondary — no GPL Timeline source.

Accepts opaque move tokens so the shared ``z#zm`` loop can exercise the
binding; full Water board / waterfall engine stays deferred.
"""

from __future__ import annotations

from collections.abc import Mapping, MutableMapping
from dataclasses import dataclass

from timesio.domain.match import MatchInputResult
from timesio.enums import MatchFailureKind, MatchRulesKey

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

# Stub settle sized for MatchSettler ÷10 (winner 10 coins / loser 0).
CARD_JITSU_WATER_WIN_SCORE = 100
CARD_JITSU_WATER_LOSS_SCORE = 0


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


@dataclass
class CardJitsuWaterMatchRules:
    """Thin Water rules: opaque moves + forfeit settle; board engine deferred."""

    rules_key: MatchRulesKey = MatchRulesKey.CARD_JITSU_WATER

    def initial_state(self, seat_count: int) -> MutableMapping[str, object]:
        if seat_count < 2 or seat_count > 4:
            raise ValueError("Card-Jitsu Water supports 2–4 seats")
        return {
            "seat_count": seat_count,
            "turn": 0,
            "finished": False,
            "moves": 0,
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
        seat_count = _as_int(state.get("seat_count"), 0)
        if seat_index < 0 or seat_index >= seat_count:
            return MatchInputResult(
                accepted=False,
                reason=MatchFailureKind.INVALID_MOVE,
            )
        text = move.strip()
        if not text:
            return MatchInputResult(
                accepted=False,
                reason=MatchFailureKind.INVALID_MOVE,
            )
        # Opaque stub: accept any non-empty token; do not finish the match.
        state["moves"] = _as_int(state.get("moves"), 0) + 1
        state["turn"] = (seat_index + 1) % seat_count
        scores = {index: 0 for index in range(seat_count)}
        return MatchInputResult(
            accepted=True,
            finished=False,
            state_payload=self.wire_state(state),
            move_args=(seat_index, text),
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
        seat_count = _as_int(state.get("seat_count"), 0)
        state["finished"] = True
        # Remaining seats share the win score; forfeiter 0.
        scores = {
            index: (
                CARD_JITSU_WATER_LOSS_SCORE
                if index == seat_index
                else CARD_JITSU_WATER_WIN_SCORE
            )
            for index in range(seat_count)
        }
        return MatchInputResult(
            accepted=True,
            finished=True,
            state_payload=self.wire_state(state),
            move_args=(seat_index, 0),
            scores=scores,
        )

    def wire_state(self, state: Mapping[str, object]) -> tuple[object, ...]:
        """Compact stub payload for ``gz`` until the Water board lands."""
        return (
            _as_int(state.get("seat_count"), 0),
            _as_int(state.get("turn"), 0),
            _as_int(state.get("moves"), 0),
            1 if state.get("finished") else 0,
        )


__all__ = [
    "CARD_JITSU_WATER_ARENA_EXT_ID",
    "CARD_JITSU_WATER_LOSS_SCORE",
    "CARD_JITSU_WATER_WIN_SCORE",
    "CardJitsuWaterMatchRules",
    "DOJO_WATER_EXT_ID",
    "WATER_MAT_DEFS",
    "WATER_MAT_WADDLE_IDS",
    "WATER_SENSEI_ROOM_EXT_ID",
]
