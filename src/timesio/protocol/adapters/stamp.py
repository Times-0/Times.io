"""Stamp book wire layout helpers (AS2 + AS3 share layouts)."""

from __future__ import annotations

from collections.abc import Iterable, Sequence

from timesio.domain.stamp_cover import StampBookCoverState, StampCoverPlacement
from timesio.enums import StampCoverPlacementKind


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
    """Parse a positive penguin id from XT args (``st#gps`` / ``st#gsbcd``)."""
    return parse_stamp_id(args)


def cover_placement_token(placement: StampCoverPlacement) -> str:
    """One cover token: ``type|id|x|y|rotation|depth``."""
    return (
        f"{int(placement.kind)}|{placement.ref_id}|{placement.x}|{placement.y}|"
        f"{placement.rotation}|{placement.depth}"
    )


def cover_placement_tokens(state: StampBookCoverState) -> tuple[str, ...]:
    """Ordered cover placement XT args for ``gsbcd``."""
    return tuple(cover_placement_token(row) for row in state.placements)


def parse_cover_placement_token(token: str) -> StampCoverPlacement | None:
    """Parse one ``type|id|x|y|rotation|depth`` cover token; ``None`` if malformed."""
    parts = token.split("|")
    if len(parts) != 6:
        return None
    try:
        kind_raw, ref_id, x, y, rotation, depth = (int(part) for part in parts)
        kind = StampCoverPlacementKind(kind_raw)
    except ValueError:
        return None
    return StampCoverPlacement(
        kind=kind,
        ref_id=ref_id,
        x=x,
        y=y,
        rotation=rotation,
        depth=depth,
    )


def parse_set_cover_args(
    args: Sequence[str],
) -> tuple[int, int, int, int, list[StampCoverPlacement]] | None:
    """Decode ``st#ssbcd`` args: color, highlight, pattern, icon, *placements.

    ``None`` → parse failure. Empty placement list is valid (theme-only cover).
    """
    if len(args) < 4:
        return None
    try:
        color = int(args[0])
        highlight = int(args[1])
        pattern = int(args[2])
        icon = int(args[3])
    except ValueError:
        return None

    placements: list[StampCoverPlacement] = []
    for token in args[4:]:
        if token == "":
            continue
        parsed = parse_cover_placement_token(token)
        if parsed is None:
            return None
        placements.append(parsed)
    return color, highlight, pattern, icon, placements


__all__ = [
    "cover_placement_token",
    "cover_placement_tokens",
    "parse_cover_placement_token",
    "parse_penguin_id",
    "parse_set_cover_args",
    "parse_stamp_id",
    "stamp_id_tuple",
    "stamps_pipe_string",
]
