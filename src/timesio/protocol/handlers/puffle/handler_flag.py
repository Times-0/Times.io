"""Puffle-handler tutorial flag (`p#phg` / `p#phs`)."""

from __future__ import annotations

from timesio.domain.session import Session
from timesio.domain.world import WorldEngine
from timesio.enums import PuffleAction
from timesio.protocol.codec import DecodedPacket
from timesio.protocol.handlers.puffle.router import puffle_router
from timesio.protocol.packets import GetPuffleHandlerPacket


def _room_id(session: Session, packet: DecodedPacket) -> int:
    if packet.room_id is not None:
        return packet.room_id
    if session.player is not None and session.player.room_id is not None:
        return session.player.room_id
    return -1


@puffle_router.on(PuffleAction.GET_PUFFLE_HANDLER)
async def get_puffle_handler(
    packet: DecodedPacket,
    session: Session,
    engine: WorldEngine,
) -> None:
    player = session.player
    if player is None or engine.puffles is None:
        return
    enabled = int(engine.puffles.is_puffle_handler(player.penguin_id))
    await session.write(
        GetPuffleHandlerPacket(
            enabled=enabled,
            room_id=_room_id(session, packet),
        )
    )


@puffle_router.on(PuffleAction.SET_PUFFLE_HANDLER)
async def set_puffle_handler(
    packet: DecodedPacket,
    session: Session,
    engine: WorldEngine,
) -> None:
    del packet
    player = session.player
    if player is None or engine.puffles is None:
        return
    engine.puffles.set_puffle_handler(player.penguin_id, enabled=True)


__all__ = ["get_puffle_handler", "set_puffle_handler"]
