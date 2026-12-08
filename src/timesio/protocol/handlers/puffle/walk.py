"""``p#pw`` walk / stop-walk handler."""

from __future__ import annotations

from timesio.domain.session import Session
from timesio.domain.world import WorldEngine
from timesio.enums import PuffleAction
from timesio.protocol.adapters.puffle import walk_ack_string
from timesio.protocol.codec import DecodedPacket
from timesio.protocol.handlers.puffle import WalkPuffleBody
from timesio.protocol.handlers.puffle.router import puffle_router
from timesio.protocol.packets import WalkPufflePacket


@puffle_router.on(PuffleAction.WALK)
async def walk_puffle(
    body: WalkPuffleBody,
    packet: DecodedPacket,
    session: Session,
    engine: WorldEngine,
) -> None:
    player = session.player
    if player is None or engine.puffles is None:
        return

    result = await engine.puffles.set_walking_flag(
        player,
        body.puffle_id,
        walking=body.walking != 0,
    )
    if result is None:
        return

    room = engine.rooms.room_of(player.penguin_id)
    room_id = packet.room_id if packet.room_id is not None else (room.internal_id if room else -1)
    ack = WalkPufflePacket(
        room_id=room_id,
        penguin_id=player.penguin_id,
        puffle=walk_ack_string(body.puffle_id, walked=result.walked),
    )
    if room is None:
        await session.write(ack)
        return
    await engine.rooms.broadcast(room, ack)


__all__ = ["walk_puffle"]
