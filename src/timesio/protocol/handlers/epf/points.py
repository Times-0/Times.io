"""EPF medal / points handler (`f#epfgr`)."""

from __future__ import annotations

from timesio.domain.session import Session
from timesio.domain.world import WorldEngine
from timesio.enums import EpfAction
from timesio.protocol.codec import DecodedPacket
from timesio.protocol.handlers.epf.router import epf_router
from timesio.protocol.packets import GetAgentPointsPacket


def _room_id(session: Session, packet: DecodedPacket) -> int:
    if packet.room_id is not None:
        return packet.room_id
    if session.player is not None and session.player.room_id is not None:
        return session.player.room_id
    return -1


@epf_router.on(EpfAction.GET_AGENT_POINTS)
async def get_agent_points(
    packet: DecodedPacket,
    session: Session,
    engine: WorldEngine,
) -> None:
    """``f#epfgr`` — career medals + spendable agent medals."""
    player = session.player
    if player is None or engine.epf is None:
        return
    career, medals = await engine.epf.get_points(player.penguin_id)
    await session.write(
        GetAgentPointsPacket(
            career_medals=career,
            agent_medals=medals,
            room_id=_room_id(session, packet),
        )
    )


__all__ = ["get_agent_points"]
