"""Get Card-Jitsu Snow level handler (`ni#gsl`)."""

from __future__ import annotations

from timesio.domain.ninja import SNOW_LEVELS
from timesio.domain.session import Session
from timesio.domain.world import WorldEngine
from timesio.enums import NinjaAction
from timesio.protocol.codec import DecodedPacket
from timesio.protocol.handlers.ninja._room import room_id_for
from timesio.protocol.handlers.ninja.router import ninja_router
from timesio.protocol.packets import GetSnowLevelPacket


@ninja_router.on(NinjaAction.GET_SNOW_LEVEL)
async def get_snow_level(
    packet: DecodedPacket,
    session: Session,
    engine: WorldEngine,
) -> None:
    """``ni#gsl`` — self snow rank + raw snow progress stub token."""
    player = session.player
    if player is None or engine.ninja is None:
        return
    state = await engine.ninja.get_progress(player.penguin_id)
    await session.write(
        GetSnowLevelPacket(
            snow_rank=state.snow_rank,
            snow_progress=state.snow_progress,
            max_levels=SNOW_LEVELS,
            room_id=room_id_for(session, packet),
        )
    )


__all__ = ["get_snow_level"]
