"""Get Card-Jitsu Water level handler (`ni#gwl`)."""

from __future__ import annotations

from timesio.domain.ninja import WATER_LEVELS
from timesio.domain.session import Session
from timesio.domain.world import WorldEngine
from timesio.enums import NinjaAction
from timesio.protocol.codec import DecodedPacket
from timesio.protocol.handlers.ninja._room import room_id_for
from timesio.protocol.handlers.ninja.router import ninja_router
from timesio.protocol.packets import GetWaterLevelPacket


@ninja_router.on(NinjaAction.GET_WATER_LEVEL)
async def get_water_level(
    packet: DecodedPacket,
    session: Session,
    engine: WorldEngine,
) -> None:
    """``ni#gwl`` — self water rank + percent toward next water item."""
    player = session.player
    if player is None or engine.ninja is None:
        return
    state = await engine.ninja.get_progress(player.penguin_id)
    await session.write(
        GetWaterLevelPacket(
            water_rank=state.water_rank,
            progress_percent=engine.ninja.water_percent(state),
            max_levels=WATER_LEVELS,
            room_id=room_id_for(session, packet),
        )
    )


__all__ = ["get_water_level"]
