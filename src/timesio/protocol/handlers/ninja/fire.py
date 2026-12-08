"""Get Card-Jitsu Fire level handler (`ni#gfl`)."""

from __future__ import annotations

from timesio.domain.ninja import FIRE_LEVELS
from timesio.domain.session import Session
from timesio.domain.world import WorldEngine
from timesio.enums import NinjaAction
from timesio.protocol.codec import DecodedPacket
from timesio.protocol.handlers.ninja._room import room_id_for
from timesio.protocol.handlers.ninja.router import ninja_router
from timesio.protocol.packets import GetFireLevelPacket


@ninja_router.on(NinjaAction.GET_FIRE_LEVEL)
async def get_fire_level(
    packet: DecodedPacket,
    session: Session,
    engine: WorldEngine,
) -> None:
    """``ni#gfl`` — self fire rank + percent toward next fire item."""
    player = session.player
    if player is None or engine.ninja is None:
        return
    state = await engine.ninja.get_progress(player.penguin_id)
    await session.write(
        GetFireLevelPacket(
            fire_rank=state.fire_rank,
            progress_percent=engine.ninja.fire_percent(state),
            max_levels=FIRE_LEVELS,
            room_id=room_id_for(session, packet),
        )
    )


__all__ = ["get_fire_level"]
