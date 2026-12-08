"""Puffle inventory handlers (`p#pg` / `p#pgu`)."""

from __future__ import annotations

from timesio.domain.session import Session
from timesio.domain.world import WorldEngine
from timesio.enums import PuffleAction
from timesio.protocol.adapters.puffle import my_puffles_string, player_puffles_string
from timesio.protocol.codec import DecodedPacket
from timesio.protocol.handlers.puffle import GetPlayerPufflesBody
from timesio.protocol.handlers.puffle.router import puffle_router
from timesio.protocol.packets import GetMyPufflesPacket, GetPlayerPufflesPacket


def _room_id(session: Session, packet: DecodedPacket) -> int:
    if packet.room_id is not None:
        return packet.room_id
    if session.player is not None and session.player.room_id is not None:
        return session.player.room_id
    return -1


@puffle_router.on(PuffleAction.GET_PLAYER_PUFFLES)
async def get_player_puffles(
    body: GetPlayerPufflesBody,
    packet: DecodedPacket,
    session: Session,
    engine: WorldEngine,
) -> None:
    if engine.puffles is None or body.penguin_id <= 0:
        return
    rows = await engine.puffles.list_owned(body.penguin_id)
    await session.write(
        GetPlayerPufflesPacket(
            puffles=player_puffles_string(rows),
            room_id=_room_id(session, packet),
        )
    )


@puffle_router.on(PuffleAction.GET_MY_PUFFLES)
async def get_my_puffles(
    packet: DecodedPacket,
    session: Session,
    engine: WorldEngine,
) -> None:
    player = session.player
    if player is None or engine.puffles is None:
        return
    rows = await engine.puffles.list_owned(player.penguin_id)
    await session.write(
        GetMyPufflesPacket(
            puffles=my_puffles_string(rows),
            room_id=_room_id(session, packet),
        )
    )


__all__ = ["get_my_puffles", "get_player_puffles"]
