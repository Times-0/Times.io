"""Centralized wire / domain error codes and XT encoding."""

from __future__ import annotations

from enum import IntEnum


class WireError(IntEnum):
    """CP wire ``e`` codes preserved from the behavior inventory."""

    ALREADY_ONLINE = 3
    LOGIN_FAIL = 101
    BUSY = 200
    FULL = 210
    WORLD_FULL = 211
    MISSING_ITEM = 212
    WRONG_TYPE = 213
    MEMBER_ONLY = 999

    def packet(self, room_id: int = -1) -> str:
        """XT error packet ``%xt%e%<room>%<code>%``."""
        return encode_xt_error(int(self), room_id=room_id)


# Domain alias used by room join gates (same IntEnum members).
RoomError = WireError


def encode_xt_error(code: int, room_id: int = -1) -> str:
    """Build an XT error packet without trailing NUL."""
    return f"%xt%e%{room_id}%{code}%"


# Back-compat name used by protocol exports / golden tests.
encode_error = encode_xt_error
