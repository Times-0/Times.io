"""AS2 / AS3 igloo join-player id quirks (capability layout only)."""

from __future__ import annotations

from timesio.enums import Capability, IglooPlaceType

# Client-facing igloo ``ext_id`` = owner penguin id + this offset (AS2 map convention).
IGLOO_EXT_ID_OFFSET = 1000
# Distinct backyard ``ext_id`` so live RoomService can key one instance per ext_id.
BACKYARD_EXT_ID_OFFSET = 2000


def igloo_ext_id(owner_id: int) -> int:
    """Catalog/client ext id for an owner's igloo shell."""
    return owner_id + IGLOO_EXT_ID_OFFSET


def backyard_ext_id(owner_id: int) -> int:
    """Catalog/client ext id for an owner's backyard (Times.io distinct key)."""
    return owner_id + BACKYARD_EXT_ID_OFFSET


def ext_id_for_place(owner_id: int, place_type: IglooPlaceType) -> int:
    if place_type is IglooPlaceType.BACKYARD:
        return backyard_ext_id(owner_id)
    return igloo_ext_id(owner_id)


def decode_join_player_args(
    player_ref: int,
    place_type_raw: str | None,
    *,
    capability: Capability,
) -> tuple[int, IglooPlaceType]:
    """Decode ``j#jp`` args into ``(owner_id, place_type)``.

    AS2 clients send ``owner_id + 1000`` and omit type (always igloo).
    AS3 clients send ``owner_id`` plus ``igloo`` / ``backyard``.
    """
    if capability is Capability.AS2:
        return player_ref - IGLOO_EXT_ID_OFFSET, IglooPlaceType.IGLOO
    raw = (place_type_raw or IglooPlaceType.IGLOO.value).strip().lower()
    try:
        place_type = IglooPlaceType(raw)
    except ValueError:
        place_type = IglooPlaceType.IGLOO
    return player_ref, place_type


__all__ = [
    "BACKYARD_EXT_ID_OFFSET",
    "IGLOO_EXT_ID_OFFSET",
    "backyard_ext_id",
    "decode_join_player_args",
    "ext_id_for_place",
    "igloo_ext_id",
]
