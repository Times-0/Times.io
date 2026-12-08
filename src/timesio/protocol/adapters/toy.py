"""Toy bag / open-book wire layout helpers (AS2 + AS3 share layouts)."""

from __future__ import annotations

from collections.abc import Iterable, Sequence


def toy_bag_ids(owned: Iterable[int]) -> tuple[int, ...]:
    """Sorted owned toy ids for stable inventory snapshots."""
    return tuple(sorted(int(toy_id) for toy_id in owned))


def parse_toy_id(args: Sequence[str]) -> int | None:
    """Parse a positive toy / book id from ``t#at`` args."""
    if not args:
        return None
    token = args[0].strip()
    if not token or not token.isdigit():
        return None
    value = int(token)
    return value if value >= 1 else None


__all__ = ["parse_toy_id", "toy_bag_ids"]
