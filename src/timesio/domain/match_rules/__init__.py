"""Pluggable multiplayer :class:`~timesio.domain.match.MatchRules` modules.

Built-in variants register through the trusted
:class:`~timesio.domain.extensions.ModuleRegistry` at process startup.
"""

from __future__ import annotations

from timesio.domain.match_rules.find_four import (
    FIND_FOUR_COLUMN_COUNT,
    FIND_FOUR_DRAW_SCORE,
    FIND_FOUR_LOSS_SCORE,
    FIND_FOUR_ROW_COUNT,
    FIND_FOUR_WIN_LENGTH,
    FIND_FOUR_WIN_SCORE,
    FindFourMatchRules,
    parse_find_four_move,
)

__all__ = [
    "FIND_FOUR_COLUMN_COUNT",
    "FIND_FOUR_DRAW_SCORE",
    "FIND_FOUR_LOSS_SCORE",
    "FIND_FOUR_ROW_COUNT",
    "FIND_FOUR_WIN_LENGTH",
    "FIND_FOUR_WIN_SCORE",
    "FindFourMatchRules",
    "parse_find_four_move",
]
