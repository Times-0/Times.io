"""Stamp book wire layout helpers (AS2 + AS3 share layouts)."""

from __future__ import annotations

from collections.abc import Iterable, Sequence


def stamps_pipe_string(stamp_ids: Iterable[int]) -> str:
    """Pipe-joined stamp ids for ``gps`` / ``gmres`` payloads."""
    return "|".join(str(int(stamp_id)) for stamp_id in stamp_ids)


def stamp_id_tuple(stamp_ids: Iterable[int]) -> tuple[int, ...]:
    """Stable ordered stamp ids for outbound packets."""
    return tuple(int(stamp_id) for stamp_id in stamp_ids)


def parse_stamp_id(args: Sequence[str]) -> int | None:
    """Parse a positive stamp id from XT args."""
    if not args:
        return None
    token = args[0].strip()
    if not token or not token.isdigit():
        return None
    value = int(token)
    return value if value >= 1 else None


def parse_penguin_id(args: Sequence[str]) -> int | None:
    """Parse a positive penguin id from XT args (``st#gps``)."""
    return parse_stamp_id(args)


__all__ = [
    "parse_penguin_id",
    "parse_stamp_id",
    "stamp_id_tuple",
    "stamps_pipe_string",
]
