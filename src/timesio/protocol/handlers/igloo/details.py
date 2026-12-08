"""Igloo details handler (`g#gm`) — includes furniture layout string."""

from __future__ import annotations

from timesio.domain.session import Session
from timesio.domain.world import WorldEngine
from timesio.enums import Capability, IglooAction
from timesio.protocol.adapters.furniture import (
    active_igloo_details_string,
    legacy_igloo_details_string,
)
from timesio.protocol.codec import DecodedPacket
from timesio.protocol.handlers.igloo import GetIglooDetailsBody
from timesio.protocol.handlers.igloo.router import igloo_router
from timesio.protocol.packets import GetIglooDetailsPacket


def _room_id(session: Session, packet: DecodedPacket) -> int:
    if packet.room_id is not None:
        return packet.room_id
    if session.player is not None and session.player.room_id is not None:
        return session.player.room_id
    return -1


@igloo_router.on(IglooAction.GET_IGLOO_DETAILS)
async def get_igloo_details(
    body: GetIglooDetailsBody,
    packet: DecodedPacket,
    session: Session,
    engine: WorldEngine,
) -> None:
    """``g#gm`` — igloo shell + furniture layout for ``owner_id``."""
    player = session.player
    if player is None or engine.furniture is None:
        return
    if body.owner_id <= 0:
        return

    home = await engine.furniture.ensure_home(body.owner_id)
    if player.capability is Capability.AS3:
        details = active_igloo_details_string(home)
    else:
        details = legacy_igloo_details_string(home)

    await session.write(
        GetIglooDetailsPacket(
            owner_id=body.owner_id,
            details=details,
            room_id=_room_id(session, packet),
        )
    )


__all__ = ["get_igloo_details"]
