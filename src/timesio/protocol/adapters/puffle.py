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


def my_puffle_stats_string(puffles: list[OwnedPuffle]) -> str:
    """``pgmps`` payload: ``id|hunger|health|rest|health`` joined by ``,``.

    AS3 clients expect four meter slots (food/play/rest/clean). Times.io's three
    meters map hunger→food, health→play, rest→rest, health→clean.
    """
    return ",".join(
        "|".join(
            [
                str(row.puffle_id),
                str(row.care.hunger),
                str(row.care.health),
                str(row.care.rest),
                str(row.care.health),
            ]
        )
        for row in puffles
    )


def care_items_string(items: list[tuple[int, int]]) -> str:
    """``pgpi`` payload: ``item_id|quantity`` joined by ``%``."""
    return "%".join(f"{item_id}|{quantity}" for item_id, quantity in items)


def care_delivery_string(puffle: OwnedPuffle, *, celebration: bool) -> str:
    """``pcid`` delivery token: ``id|hunger|health|rest|health|celebration``."""
    return "|".join(
        [
            str(puffle.puffle_id),
            str(puffle.care.hunger),
            str(puffle.care.health),
            str(puffle.care.rest),
            str(puffle.care.health),
            str(int(celebration)),
        ]
    )


__all__ = [
    "WALK_ACK_EMPTY_SLOTS",
    "care_delivery_string",
    "care_items_string",
    "care_puffle_string",
    "my_puffle_stats_string",
    "my_puffles_string",
    "player_puffles_string",
    "walk_ack_string",
]
