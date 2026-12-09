"""Paint By Letters books 917–919 — solo score / rules / stamps surface.

Clean-room (Apache-2.0): Timeline crumbs + Club Penguin wiki coin tables as
primary (wiki verifies Timeline room ids / empty stamp group); MIT Houdini
``default_score_games`` RAW settle + ``zo`` stamp end-screen field shape
secondary. No GPL Timeline source copied.

Timeline ``games.json`` binds ``book1``/``book2``/``book3`` to rooms **917** /
**918** / **919** with ``stamp_group_id`` **0**. Wiki coin totals equal the
client end-screen coins (My Puffle max **250**, Burnt Out Bulbs / Lime Green
Dojo Clean max **800**). Houdini lists 917–919 in ``default_score_games``
(score credited 1:1). Timeline's generic solo ``handleGameOver`` always uses
``round(score/10)``; applying that to wiki coin scores would under-credit —
Times.io follows **wiki coin tables + Houdini RAW** for these books (empty
stamp group still matches Timeline). Shared arcade session spine keeps the
end-screen until ``z#lz``; ``zo`` stamp fields use :class:`GameEndStampInfo`.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from types import MappingProxyType

from timesio.domain.game_session import MiniGameDefinition, ScoreCreditMode
from timesio.domain.games.end_stamp import GameEndStampInfo
from timesio.domain.match import DEFAULT_MAX_SETTLE_COINS
from timesio.enums import MatchFailureKind, PaintByLettersBook, SoloGameRulesKey
from timesio.errors import MatchError
from timesio.protocol.adapters.stamp import stamps_pipe_string

PAINT_BY_LETTERS_STAMP_GROUP_ID = 0  # Timeline games.json

# Soft anti-cheat: wiki max is 800; allow a little headroom for remakes.
PAINT_BY_LETTERS_MAX_CLIENT_SCORE = 2_000


@dataclass(frozen=True, slots=True)
class PaintByLettersBookSpec:
    """Per-book wiki coin table (Help Force / Club Penguin wiki)."""

    book: PaintByLettersBook
    room_ext_id: int
    definition_key: str
    display_name: str
    base_coins: int
    bonus_coin_value: int
    bonus_coin_count: int
    all_found_bonus: int
    max_coins: int


_PAINT_BY_LETTERS_BOOK_SPECS: dict[PaintByLettersBook, PaintByLettersBookSpec] = {
    PaintByLettersBook.MY_PUFFLE: PaintByLettersBookSpec(
        book=PaintByLettersBook.MY_PUFFLE,
        room_ext_id=917,
        definition_key="paint",
        display_name="Paint By Letters",
        base_coins=50,
        bonus_coin_value=20,
        bonus_coin_count=5,
        all_found_bonus=100,
        max_coins=250,  # 50 + 5×20 + 100
    ),
    PaintByLettersBook.BURNT_OUT_BULBS: PaintByLettersBookSpec(
        book=PaintByLettersBook.BURNT_OUT_BULBS,
        room_ext_id=918,
        definition_key="paint2",
        display_name="Paint By Letters Book 2",
        base_coins=220,
        bonus_coin_value=40,
        bonus_coin_count=7,
        all_found_bonus=300,
        max_coins=800,  # 220 + 7×40 + 300
    ),
    PaintByLettersBook.LIME_GREEN_DOJO_CLEAN: PaintByLettersBookSpec(
        book=PaintByLettersBook.LIME_GREEN_DOJO_CLEAN,
        room_ext_id=919,
        definition_key="paint3",
        display_name="Paint By Letters Book 3",
        base_coins=160,
        bonus_coin_value=60,
        bonus_coin_count=8,
        all_found_bonus=300,
        # Raw sum 160+480+300=940; client / wiki end-screen caps at 800.
        max_coins=800,
    ),
}

PAINT_BY_LETTERS_BOOK_SPECS: Mapping[PaintByLettersBook, PaintByLettersBookSpec] = (
    MappingProxyType(_PAINT_BY_LETTERS_BOOK_SPECS)
)

_ROOM_TO_BOOK: dict[int, PaintByLettersBook] = {
    spec.room_ext_id: book for book, spec in _PAINT_BY_LETTERS_BOOK_SPECS.items()
}


def paint_by_letters_book_for_room(room_ext_id: int) -> PaintByLettersBook:
    try:
        return _ROOM_TO_BOOK[room_ext_id]
    except KeyError as exc:
        raise MatchError(MatchFailureKind.WRONG_ROOM) from exc


@dataclass(frozen=True, slots=True)
class PaintByLettersRunSummary:
    """Server-side reconstruction helpers for wiki scoring (not inbound XT)."""

    book: PaintByLettersBook = PaintByLettersBook.MY_PUFFLE
    completed: bool = True
    bonus_coins_found: int = 0
    # Override: treat as the client ``zo`` score (coins; RAW 1:1).
    settle_score: int | None = None


@dataclass(frozen=True, slots=True)
class PaintByLettersSettle:
    """Coins after RAW credit (+ optional all-stamps double) and stamp fields."""

    score: int
    coins: int
    doubled: bool
    stamp_info: GameEndStampInfo


@dataclass(frozen=True, slots=True)
class PaintByLettersRules:
    """Authoritative Paint By Letters scoring + stamp end-screen surface."""

    book: PaintByLettersBook = PaintByLettersBook.MY_PUFFLE
    rules_key: SoloGameRulesKey = SoloGameRulesKey.PAINT_BY_LETTERS
    stamp_group_id: int = PAINT_BY_LETTERS_STAMP_GROUP_ID
    max_client_score: int = PAINT_BY_LETTERS_MAX_CLIENT_SCORE
    max_settle_coins: int = DEFAULT_MAX_SETTLE_COINS
    # Timeline stamp_group_id 0 — classic Disney awarded no PBL stamps.
    stamp_ids: tuple[int, ...] = ()

    @classmethod
    def for_room(
        cls,
        room_ext_id: int,
        *,
        stamp_ids: Sequence[int] = (),
    ) -> PaintByLettersRules:
        return cls(
            book=paint_by_letters_book_for_room(room_ext_id),
            stamp_ids=tuple(stamp_ids),
        )

    @property
    def spec(self) -> PaintByLettersBookSpec:
        return PAINT_BY_LETTERS_BOOK_SPECS[self.book]

    @property
    def room_ext_id(self) -> int:
        return self.spec.room_ext_id

    @property
    def base_coins(self) -> int:
        return self.spec.base_coins

    @property
    def bonus_coin_value(self) -> int:
        return self.spec.bonus_coin_value

    @property
    def bonus_coin_count(self) -> int:
        return self.spec.bonus_coin_count

    @property
    def all_found_bonus(self) -> int:
        return self.spec.all_found_bonus

    @property
    def max_coins(self) -> int:
        return self.spec.max_coins

    def wiki_coins_for_run(self, run: PaintByLettersRunSummary) -> int:
        """Wiki coin total for a reconstructed run (before RAW settle)."""
        if run.book is not self.book:
            raise MatchError(MatchFailureKind.SCORE_REJECTED)
        found = int(run.bonus_coins_found)
        if found < 0 or found > self.bonus_coin_count:
            raise MatchError(MatchFailureKind.SCORE_REJECTED)
        if not run.completed:
            # Wiki / Disney Online Worlds: quit early → bonus coins only.
            return found * self.bonus_coin_value
        total = self.base_coins + found * self.bonus_coin_value
        if found == self.bonus_coin_count:
            total += self.all_found_bonus
        return min(total, self.max_coins)

    def client_score_for_run(self, run: PaintByLettersRunSummary) -> int:
        """Client-reported ``zo`` score (coins; Houdini RAW 1:1)."""
        if run.settle_score is not None:
            if run.settle_score < 0:
                raise MatchError(MatchFailureKind.SCORE_REJECTED)
            return int(run.settle_score)
        return self.wiki_coins_for_run(run)

    def coins_for_score(self, score: int) -> int:
        """Map client score → coins (Houdini RAW; rejects over book / soft cap)."""
        if score < 0 or score > self.max_client_score:
            raise MatchError(MatchFailureKind.SCORE_REJECTED)
        if score > self.max_coins:
            raise MatchError(MatchFailureKind.SCORE_REJECTED)
        coins = int(score)
        if coins > self.max_settle_coins:
            raise MatchError(MatchFailureKind.SCORE_REJECTED)
        return coins

    def all_stamps_owned(self, owned_stamp_ids: Sequence[int]) -> bool:
        if not self.stamp_ids:
            return False
        owned = set(owned_stamp_ids)
        return all(stamp_id in owned for stamp_id in self.stamp_ids)

    def game_end_stamp_info(
        self,
        *,
        owned_stamp_ids: Sequence[int],
        recent_stamp_ids: Sequence[int],
        total_stamps: int | None = None,
    ) -> GameEndStampInfo:
        group = set(self.stamp_ids)
        owned_in_group = sorted(
            stamp_id for stamp_id in owned_stamp_ids if stamp_id in group
        )
        recent_in_group = [
            stamp_id for stamp_id in recent_stamp_ids if stamp_id in group
        ]
        owned_all = (
            int(total_stamps) if total_stamps is not None else len(owned_stamp_ids)
        )
        return GameEndStampInfo(
            recent_stamp_ids=stamps_pipe_string(recent_in_group),
            stamps_collected=len(owned_in_group),
            stamps_total=len(self.stamp_ids),
            total_stamps=max(0, owned_all),
        )

    def settle(
        self,
        score: int,
        *,
        owned_stamp_ids: Sequence[int] = (),
        recent_stamp_ids: Sequence[int] = (),
        total_stamps: int | None = None,
    ) -> PaintByLettersSettle:
        coins = self.coins_for_score(score)
        doubled = self.all_stamps_owned(owned_stamp_ids)
        if doubled:
            coins *= 2
            if coins > self.max_settle_coins:
                raise MatchError(MatchFailureKind.SCORE_REJECTED)
        stamp_info = self.game_end_stamp_info(
            owned_stamp_ids=owned_stamp_ids,
            recent_stamp_ids=recent_stamp_ids,
            total_stamps=total_stamps,
        )
        return PaintByLettersSettle(
            score=score,
            coins=coins,
            doubled=doubled,
            stamp_info=stamp_info,
        )


def _definition_for(book: PaintByLettersBook) -> MiniGameDefinition:
    spec = PAINT_BY_LETTERS_BOOK_SPECS[book]
    return MiniGameDefinition(
        key=spec.definition_key,
        name=spec.display_name,
        room_ext_id=spec.room_ext_id,
        score_mode=ScoreCreditMode.RAW_SCORE,
        rules_key=SoloGameRulesKey.PAINT_BY_LETTERS.value,
        stamp_ids=(),
        max_coins=spec.max_coins,
    )


PAINT_BY_LETTERS_RULES = PaintByLettersRules(book=PaintByLettersBook.MY_PUFFLE)
PAINT_BY_LETTERS_BOOK2_RULES = PaintByLettersRules(
    book=PaintByLettersBook.BURNT_OUT_BULBS
)
PAINT_BY_LETTERS_BOOK3_RULES = PaintByLettersRules(
    book=PaintByLettersBook.LIME_GREEN_DOJO_CLEAN
)

PAINT_BY_LETTERS = _definition_for(PaintByLettersBook.MY_PUFFLE)
PAINT_BY_LETTERS_BOOK2 = _definition_for(PaintByLettersBook.BURNT_OUT_BULBS)
PAINT_BY_LETTERS_BOOK3 = _definition_for(PaintByLettersBook.LIME_GREEN_DOJO_CLEAN)

__all__ = [
    "PAINT_BY_LETTERS",
    "PAINT_BY_LETTERS_BOOK2",
    "PAINT_BY_LETTERS_BOOK2_RULES",
    "PAINT_BY_LETTERS_BOOK3",
    "PAINT_BY_LETTERS_BOOK3_RULES",
    "PAINT_BY_LETTERS_BOOK_SPECS",
    "PAINT_BY_LETTERS_MAX_CLIENT_SCORE",
    "PAINT_BY_LETTERS_RULES",
    "PAINT_BY_LETTERS_STAMP_GROUP_ID",
    "GameEndStampInfo",
    "PaintByLettersBookSpec",
    "PaintByLettersRules",
    "PaintByLettersRunSummary",
    "PaintByLettersSettle",
    "paint_by_letters_book_for_room",
]
