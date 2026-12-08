"""Clothing equip / unequip handlers (`s#upc` … `s#upp`)."""

from __future__ import annotations

from timesio.domain.inventory import SETTING_SLOT, InventoryError
from timesio.domain.player import PlayerRuntime
from timesio.domain.session import Session
from timesio.domain.world import WorldEngine
from timesio.enums import SettingAction
from timesio.protocol.codec import DecodedPacket
from timesio.protocol.handlers.setting import EquipItemBody
from timesio.protocol.handlers.setting.router import setting_router
from timesio.protocol.packets import UpdatePlayerClothingPacket


def _room_id(session: Session, packet: DecodedPacket) -> int:
    if packet.room_id is not None:
        return packet.room_id
    if session.player is not None and session.player.room_id is not None:
        return session.player.room_id
    return -1


def _apply_runtime(player: PlayerRuntime, action: SettingAction, item_id: int) -> None:
    slot = SETTING_SLOT[action]
    setattr(player, slot.value, item_id)


async def _equip_slot(
    *,
    action: SettingAction,
    body: EquipItemBody,
    packet: DecodedPacket,
    session: Session,
    engine: WorldEngine,
) -> None:
    player = session.player
    if player is None or engine.inventory is None:
        return
    try:
        result = await engine.inventory.equip(player.penguin_id, action, body.item_id)
    except InventoryError:
        # Silent reject matches classic client contracts (invalid equip is a no-op).
        return

    _apply_runtime(player, result.action, result.item_id)
    room = (
        None
        if player.room_id is None
        else engine.rooms.get_by_internal(player.room_id)
    )
    if room is None:
        await session.write(
            UpdatePlayerClothingPacket(
                action=result.action,
                penguin_id=player.penguin_id,
                item_id=result.item_id,
                room_id=_room_id(session, packet),
            )
        )
        return
    await engine.rooms.broadcast(
        room,
        UpdatePlayerClothingPacket(
            action=result.action,
            penguin_id=player.penguin_id,
            item_id=result.item_id,
            room_id=room.internal_id,
        ),
    )


@setting_router.on(SettingAction.UPDATE_COLOR)
async def update_color(
    body: EquipItemBody,
    packet: DecodedPacket,
    session: Session,
    engine: WorldEngine,
) -> None:
    """``s#upc`` — equip color (cannot unequip)."""
    await _equip_slot(
        action=SettingAction.UPDATE_COLOR,
        body=body,
        packet=packet,
        session=session,
        engine=engine,
    )


@setting_router.on(SettingAction.UPDATE_HEAD)
async def update_head(
    body: EquipItemBody,
    packet: DecodedPacket,
    session: Session,
    engine: WorldEngine,
) -> None:
    """``s#uph`` — equip or remove head item."""
    await _equip_slot(
        action=SettingAction.UPDATE_HEAD,
        body=body,
        packet=packet,
        session=session,
        engine=engine,
    )


@setting_router.on(SettingAction.UPDATE_FACE)
async def update_face(
    body: EquipItemBody,
    packet: DecodedPacket,
    session: Session,
    engine: WorldEngine,
) -> None:
    """``s#upf`` — equip or remove face item."""
    await _equip_slot(
        action=SettingAction.UPDATE_FACE,
        body=body,
        packet=packet,
        session=session,
        engine=engine,
    )


@setting_router.on(SettingAction.UPDATE_NECK)
async def update_neck(
    body: EquipItemBody,
    packet: DecodedPacket,
    session: Session,
    engine: WorldEngine,
) -> None:
    """``s#upn`` — equip or remove neck item."""
    await _equip_slot(
        action=SettingAction.UPDATE_NECK,
        body=body,
        packet=packet,
        session=session,
        engine=engine,
    )


@setting_router.on(SettingAction.UPDATE_BODY)
async def update_body(
    body: EquipItemBody,
    packet: DecodedPacket,
    session: Session,
    engine: WorldEngine,
) -> None:
    """``s#upb`` — equip or remove body item."""
    await _equip_slot(
        action=SettingAction.UPDATE_BODY,
        body=body,
        packet=packet,
        session=session,
        engine=engine,
    )


@setting_router.on(SettingAction.UPDATE_HAND)
async def update_hand(
    body: EquipItemBody,
    packet: DecodedPacket,
    session: Session,
    engine: WorldEngine,
) -> None:
    """``s#upa`` — equip or remove hand item."""
    await _equip_slot(
        action=SettingAction.UPDATE_HAND,
        body=body,
        packet=packet,
        session=session,
        engine=engine,
    )


@setting_router.on(SettingAction.UPDATE_FEET)
async def update_feet(
    body: EquipItemBody,
    packet: DecodedPacket,
    session: Session,
    engine: WorldEngine,
) -> None:
    """``s#upe`` — equip or remove feet item."""
    await _equip_slot(
        action=SettingAction.UPDATE_FEET,
        body=body,
        packet=packet,
        session=session,
        engine=engine,
    )


@setting_router.on(SettingAction.UPDATE_FLAG)
async def update_flag(
    body: EquipItemBody,
    packet: DecodedPacket,
    session: Session,
    engine: WorldEngine,
) -> None:
    """``s#upl`` — equip or remove flag / pin."""
    await _equip_slot(
        action=SettingAction.UPDATE_FLAG,
        body=body,
        packet=packet,
        session=session,
        engine=engine,
    )


@setting_router.on(SettingAction.UPDATE_PHOTO)
async def update_photo(
    body: EquipItemBody,
    packet: DecodedPacket,
    session: Session,
    engine: WorldEngine,
) -> None:
    """``s#upp`` — equip or remove photo / background."""
    await _equip_slot(
        action=SettingAction.UPDATE_PHOTO,
        body=body,
        packet=packet,
        session=session,
        engine=engine,
    )


__all__ = [
    "update_body",
    "update_color",
    "update_face",
    "update_feet",
    "update_flag",
    "update_hand",
    "update_head",
    "update_neck",
    "update_photo",
]
