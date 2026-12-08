"""Ignore / block-list wire layout helpers (AS2 + AS3 share layouts)."""

from __future__ import annotations

from collections.abc import Iterable

from timesio.domain.ignore import IgnoreEntry


def ignore_row_token(entry: IgnoreEntry) -> str:
    """One ``gn`` list row: ``id|nickname``."""
    return f"{int(entry.ignored_id)}|{entry.nickname}"


def ignore_row_tokens(entries: Iterable[IgnoreEntry]) -> tuple[str, ...]:
    """Ordered ignore rows for ``GetIgnoreListPacket``."""
    return tuple(ignore_row_token(entry) for entry in entries)


__all__ = [
    "ignore_row_token",
    "ignore_row_tokens",
]
