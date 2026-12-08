"""Clothing inventory / outfit wire layout helpers (AS2 + AS3 share layouts)."""

from __future__ import annotations

from collections.abc import Iterable, Sequence


def inventory_item_ids(owned: Iterable[int]) -> tuple[int, ...]:
    """Sorted owned item ids for ``GetInventoryPacket`` (stable wire order)."""
    return tuple(sorted(int(item_id) for item_id in owned))


def parse_item_id(args: Sequence[str]) -> int | None:
    """Parse a single clothing item id from XT args (``0`` allowed for unequip)."""
    if not args:
        return None
    token = args[0].strip()
    if not token:
        return None
    if token[0] in "+-" and not token[1:].isdigit():
        return None
    if token[0] not in "+-" and not token.isdigit():
        return None
    return int(token)


__all__ = ["inventory_item_ids", "parse_item_id"]
