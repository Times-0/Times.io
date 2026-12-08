"""Buddy / friends-list wire layout helpers (AS2 + AS3 share layouts)."""

from __future__ import annotations

from collections.abc import Iterable

from timesio.domain.friends import BuddyListEntry


def buddy_row_token(entry: BuddyListEntry) -> str:
    """One ``gb`` list row: ``id|nickname|online`` (``0``/``1``)."""
    return f"{int(entry.friend_id)}|{entry.nickname}|{int(entry.online)}"


def buddy_row_tokens(entries: Iterable[BuddyListEntry]) -> tuple[str, ...]:
    """Ordered buddy rows for ``GetBuddiesPacket``."""
    return tuple(buddy_row_token(entry) for entry in entries)


__all__ = [
    "buddy_row_token",
    "buddy_row_tokens",
]
