"""System Defender medal grant handler (`f#epfgrantreward`)."""

from __future__ import annotations

from timesio.domain.epf import EpfError
from timesio.domain.session import Session
from timesio.domain.world import WorldEngine
from timesio.enums import EpfAction
from timesio.protocol.codec import DecodedPacket
from timesio.protocol.handlers.epf import GrantEpfRewardBody
from timesio.protocol.handlers.epf._room import room_id_for
from timesio.protocol.handlers.epf.router import epf_router
from timesio.protocol.packets import GetAgentPointsPacket


@epf_router.on(EpfAction.GRANT_REWARD)
async def grant_epf_reward(
    body: GrantEpfRewardBody,
    packet: DecodedPacket,
    session: Session,
    engine: WorldEngine,
) -> None:
    """``f#epfgrantreward`` — System Defender medal award (cap 45); reply ``epfgr``."""
    player = session.player
    if player is None or engine.epf is None:
        return
    try:
        state = await engine.epf.grant_system_defender_reward(
            player.penguin_id,
            body.medals,
        )
    except EpfError:
        return
    await session.write(
        GetAgentPointsPacket(
            career_medals=state.career_medals,
            agent_medals=state.agent_medals,
            room_id=room_id_for(session, packet),
        )
    )


__all__ = ["grant_epf_reward"]
