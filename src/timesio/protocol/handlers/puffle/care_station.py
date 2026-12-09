"""Care-station menu XT (`p#carestationmenu` / `carestationmenuchoice`)."""

from __future__ import annotations

from timesio.domain.puffle import CARE_STATION_MENU_OPTIONS
from timesio.domain.session import Session
from timesio.domain.world import WorldEngine
from timesio.enums import PuffleAction
from timesio.protocol.codec import DecodedPacket
from timesio.protocol.handlers.puffle import CareItemIdBody
from timesio.protocol.handlers.puffle.router import puffle_router
from timesio.protocol.packets import (
    CareStationMenuChoicePacket,
    CareStationMenuPacket,
    WireEncodable,
)


def _room_id(session: Session, packet: DecodedPacket) -> int:
    if packet.room_id is not None:
        return packet.room_id
    if session.player is not None and session.player.room_id is not None:
        return session.player.room_id
    return -1


async def _broadcast(
    engine: WorldEngine,
    session: Session,
    packet: WireEncodable,
) -> None:
    player = session.player
    if player is None:
        await session.write(packet)
        return
    room = engine.rooms.room_of(player.penguin_id)
    if room is None:
        await session.write(packet)
        return
    await engine.rooms.broadcast(room, packet)


@puffle_router.on(PuffleAction.CARE_STATION_MENU)
async def care_station_menu(
    packet: DecodedPacket,
    session: Session,
    engine: WorldEngine,
) -> None:
    player = session.player
    if player is None or engine.puffles is None:
        return
    await session.write(
        CareStationMenuPacket(
            options=CARE_STATION_MENU_OPTIONS,
            room_id=_room_id(session, packet),
        )
    )


@puffle_router.on(PuffleAction.CARE_STATION_MENU_CHOICE)
async def care_station_menu_choice(
    body: CareItemIdBody,
    packet: DecodedPacket,
    session: Session,
    engine: WorldEngine,
) -> None:
    player = session.player
    if player is None or engine.puffles is None:
        return
    await _broadcast(
        engine,
        session,
        CareStationMenuChoicePacket(
            penguin_id=player.penguin_id,
            item_id=body.item_id,
            room_id=_room_id(session, packet),
        ),
    )


__all__ = ["care_station_menu", "care_station_menu_choice"]
