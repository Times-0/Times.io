"""EPF agent status handlers (`f#epfga` / `f#epfsa`)."""

from __future__ import annotations

from timesio.domain.session import Session
from timesio.domain.world import WorldEngine
from timesio.enums import EpfAction
from timesio.protocol.codec import DecodedPacket
from timesio.protocol.handlers.epf.router import epf_router
from timesio.protocol.packets import GetAgentStatusPacket, SetAgentStatusPacket


def _room_id(session: Session, packet: DecodedPacket) -> int:
    if packet.room_id is not None:
        return packet.room_id
    if session.player is not None and session.player.room_id is not None:
        return session.player.room_id
    return -1


@epf_router.on(EpfAction.GET_AGENT_STATUS)
async def get_agent_status(
    packet: DecodedPacket,
    session: Session,
    engine: WorldEngine,
) -> None:
    """``f#epfga`` — report whether the penguin is an EPF/PSA agent."""
    player = session.player
    if player is None or engine.epf is None:
        return
    state = await engine.epf.get_agent(player.penguin_id)
    player.is_agent = state.is_agent
    await session.write(
        GetAgentStatusPacket(
            is_agent=int(state.is_agent),
            room_id=_room_id(session, packet),
        )
    )


@epf_router.on(EpfAction.SET_AGENT_STATUS)
async def set_agent_status(
    packet: DecodedPacket,
    session: Session,
    engine: WorldEngine,
) -> None:
    """``f#epfsa`` — activate agent status (spy-phone recruitment)."""
    player = session.player
    if player is None or engine.epf is None:
        return
    state = await engine.epf.activate_agent(player.penguin_id)
    player.is_agent = state.is_agent
    await session.write(
        SetAgentStatusPacket(
            is_agent=int(state.is_agent),
            room_id=_room_id(session, packet),
        )
    )


__all__ = ["get_agent_status", "set_agent_status"]
