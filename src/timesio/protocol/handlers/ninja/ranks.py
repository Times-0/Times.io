"""Get ninja ranks handler (`ni#gnr`)."""

from __future__ import annotations

from timesio.domain.session import Session
from timesio.domain.world import WorldEngine
from timesio.enums import NinjaAction
from timesio.protocol.codec import DecodedPacket
from timesio.protocol.handlers.ninja import GetNinjaRanksBody
from timesio.protocol.handlers.ninja._room import room_id_for
from timesio.protocol.handlers.ninja.router import ninja_router
from timesio.protocol.packets import GetNinjaRanksPacket


@ninja_router.on(NinjaAction.GET_NINJA_RANKS)
async def get_ninja_ranks(
    body: GetNinjaRanksBody,
    packet: DecodedPacket,
    session: Session,
    engine: WorldEngine,
) -> None:
    """``ni#gnr`` — belt + fire / water / snow ranks for a penguin."""
    if session.player is None or engine.ninja is None:
        return
    state = await engine.ninja.get_progress(body.penguin_id)
    await session.write(
        GetNinjaRanksPacket(
            penguin_id=body.penguin_id,
            belt_rank=state.rank,
            fire_rank=state.fire_rank,
            water_rank=state.water_rank,
            snow_rank=state.snow_rank,
            room_id=room_id_for(session, packet),
        )
    )


__all__ = ["get_ninja_ranks"]
