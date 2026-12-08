"""Get ninja level handler (`ni#gnl`)."""

from __future__ import annotations

from timesio.domain.ninja import NINJA_BELT_LEVELS
from timesio.domain.session import Session
from timesio.domain.world import WorldEngine
from timesio.enums import NinjaAction
from timesio.protocol.codec import DecodedPacket
from timesio.protocol.handlers.ninja._room import room_id_for
from timesio.protocol.handlers.ninja.router import ninja_router
from timesio.protocol.packets import GetNinjaLevelPacket


@ninja_router.on(NinjaAction.GET_NINJA_LEVEL)
async def get_ninja_level(
    packet: DecodedPacket,
    session: Session,
    engine: WorldEngine,
) -> None:
    """``ni#gnl`` — self belt rank + percent progress toward next belt."""
    player = session.player
    if player is None or engine.ninja is None:
        return
    state = await engine.ninja.get_progress(player.penguin_id)
    player.ninja_rank = state.rank
    await session.write(
        GetNinjaLevelPacket(
            belt_rank=state.rank,
            progress_percent=engine.ninja.belt_percent(state),
            max_levels=NINJA_BELT_LEVELS,
            room_id=room_id_for(session, packet),
        )
    )


__all__ = ["get_ninja_level"]
