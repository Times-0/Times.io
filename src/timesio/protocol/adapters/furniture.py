"""Furniture / igloo decoration wire string layouts (AS2 + AS3)."""

from __future__ import annotations

from collections.abc import Iterable, Sequence

from timesio.domain.furniture import (
    FurniturePlacement,
    IglooHomeState,
    OwnedFurnitureQty,
)

AS3_INVENTORY_TIMESTAMP = "0000000000"


def owned_furniture_string(rows: Sequence[OwnedFurnitureQty]) -> str:
    """AS2 ``g#gf`` inventory: ``id|qty%id|qty…``."""
    return "%".join(f"{row.furniture_type_id}|{row.quantity}" for row in rows)


def as3_furniture_inventory_string(rows: Sequence[OwnedFurnitureQty]) -> str:
    """AS3 furniture slice of ``g#gii``: ``id|ts|qty,id|ts|qty…``."""
    return ",".join(
        f"{row.furniture_type_id}|{AS3_INVENTORY_TIMESTAMP}|{row.quantity}" for row in rows
    )


def as3_owned_asset_inventory_string(ids: Sequence[int]) -> str:
    """AS3 floors / igloos / locations slice of ``g#gii``: ``id|ts,id|ts…``."""
    return ",".join(f"{asset_id}|{AS3_INVENTORY_TIMESTAMP}" for asset_id in ids)


def placement_token(placement: FurniturePlacement) -> str:
    """One layout entry: ``furnitureId|x|y|rotation|frame``."""
    return (
        f"{placement.furniture_type_id}|{placement.x}|{placement.y}|"
        f"{placement.rotation}|{placement.frame}"
    )


def furniture_layout_string(placements: Sequence[FurniturePlacement]) -> str:
    """Comma-joined layout used inside ``g#gm`` / cache keys."""
    return ",".join(placement_token(p) for p in placements)


def parse_placement_token(token: str) -> FurniturePlacement | None:
    """Parse one ``id|x|y|rotation|frame`` token; ``None`` if malformed."""
    parts = token.split("|")
    if len(parts) != 5:
        return None
    try:
        furniture_type_id, x, y, rotation, frame = (int(p) for p in parts)
    except ValueError:
        return None
    return FurniturePlacement(
        furniture_type_id=furniture_type_id,
        x=x,
        y=y,
        rotation=rotation,
        frame=frame,
    )


def parse_furniture_args(args: Iterable[str]) -> list[FurniturePlacement] | None:
    """Decode ``g#ur`` args: each XT arg is a placement, or one comma-joined blob.

    Empty / blank args → empty layout (clear all). ``None`` → parse failure.
    """
    tokens: list[str] = []
    raw = [a for a in args if a is not None]
    if not raw or (len(raw) == 1 and raw[0] == ""):
        return []
    if len(raw) == 1 and "," in raw[0]:
        tokens = [part for part in raw[0].split(",") if part]
    else:
        tokens = list(raw)

    placements: list[FurniturePlacement] = []
    for token in tokens:
        parsed = parse_placement_token(token)
        if parsed is None:
            return None
        placements.append(parsed)
    return placements


def legacy_igloo_details_string(home: IglooHomeState) -> str:
    """AS2 ``g#gm`` payload: ``type%music%floor%furnitureLayout``."""
    layout = furniture_layout_string(home.placements)
    return f"{home.igloo_type_id}%{home.music_id}%{home.floor_id}%{layout}"


def active_igloo_details_string(home: IglooHomeState, *, like_count: int = 0) -> str:
    """AS3-style active igloo string (simplified Times.io layout)."""
    layout = furniture_layout_string(home.placements)
    locked = 1 if home.locked else 0
    # id:slot:typeFlag:locked:music:floor:location:type:likes:furniture
    return (
        f"{home.penguin_id}:1:0:{locked}:{home.music_id}:{home.floor_id}:"
        f"{home.location_id}:{home.igloo_type_id}:{like_count}:{layout}"
    )


__all__ = [
    "AS3_INVENTORY_TIMESTAMP",
    "active_igloo_details_string",
    "as3_furniture_inventory_string",
    "as3_owned_asset_inventory_string",
    "furniture_layout_string",
    "legacy_igloo_details_string",
    "owned_furniture_string",
    "parse_furniture_args",
    "parse_placement_token",
    "placement_token",
]
