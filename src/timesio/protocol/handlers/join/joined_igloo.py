"""``j#gji`` get-joined-igloo / friend jump-info handler."""

from __future__ import annotations

from timesio.domain.session import Session
from timesio.domain.world import WorldEngine
from timesio.enums import JoinAction
from timesio.protocol.codec import DecodedPacket
from timesio.protocol.handlers.join.router import join_router


@join_router.on(JoinAction.GET_JOINED_IGLOO)
async def get_joined_igloo(
    packet: DecodedPacket,
    session: Session,
    engine: WorldEngine,
) -> None:
    del packet
    if session.player is None or engine.igloos is None:
        return
    await engine.igloos.send_jump_info(session, engine.players)


__all__ = ["get_joined_igloo"]
