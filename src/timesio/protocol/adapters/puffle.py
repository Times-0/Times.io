"""Puffle XT wire-string layouts (AS2-compatible client needs).

Clean-room shapes from public CP protocol docs / AS2 client expectations —
not copied from GPL Timeline source.
"""

from __future__ import annotations

from timesio.domain.puffle import OwnedPuffle

# AS2 walk-ack padding between puffle id and walked flag (client quirk).
WALK_ACK_EMPTY_SLOTS = 11


def care_puffle_string(puffle: OwnedPuffle) -> str:
    """Care / adopt payload: ``id|name|type|health|hunger|rest``."""
    return "|".join(
        [
            str(puffle.puffle_id),
            puffle.name,
            str(puffle.puffle_type_id),
            str(puffle.care.health),
            str(puffle.care.hunger),
            str(puffle.care.rest),
        ]
    )


def my_puffles_string(puffles: list[OwnedPuffle]) -> str:
    """``pgu`` list: ``id|name|type|health|hunger|rest|100|100|100`` joined by ``%``."""
    return "%".join(
        "|".join(
            [
                str(row.puffle_id),
                row.name,
                str(row.puffle_type_id),
                str(row.care.health),
                str(row.care.hunger),
                str(row.care.rest),
                "100",
                "100",
                "100",
            ]
        )
        for row in puffles
    )


def player_puffles_string(puffles: list[OwnedPuffle]) -> str:
    """``pg`` list: my-puffles fields + ``0|0|walked`` joined by ``%``."""
    return "%".join(
        "|".join(
            [
                str(row.puffle_id),
                row.name,
                str(row.puffle_type_id),
                str(row.care.health),
                str(row.care.hunger),
                str(row.care.rest),
                "100",
                "100",
                "100",
                "0",
                "0",
                str(int(row.walked)),
            ]
        )
        for row in puffles
    )


def walk_ack_string(puffle_id: int, *, walked: bool) -> str:
    """``pw`` puffle token: ``id`` + empty slots + walked flag."""
    parts = [str(puffle_id), *([""] * WALK_ACK_EMPTY_SLOTS), str(int(walked))]
    return "|".join(parts)


__all__ = [
    "WALK_ACK_EMPTY_SLOTS",
    "care_puffle_string",
    "my_puffles_string",
    "player_puffles_string",
    "walk_ack_string",
]
