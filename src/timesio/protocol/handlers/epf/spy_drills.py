"""Spy Drills entry stubs (`z#zr` / `z#zc`) — registered on the waddle router."""

from __future__ import annotations

from timesio.domain.epf import EpfError
from timesio.domain.session import Session
from timesio.domain.world import WorldEngine
from timesio.enums import WaddleAction
from timesio.protocol.codec import DecodedPacket
from timesio.protocol.handlers.epf import CompleteSpyDrillBody
from timesio.protocol.handlers.epf._room import room_id_for
from timesio.protocol.handlers.waddle.router import waddle_router
from timesio.protocol.packets import GetSpyDrillsPacket


@waddle_router.on(WaddleAction.GET_SPY_DRILLS)
async def get_spy_drills(
    packet: DecodedPacket,
    session: Session,
    engine: WorldEngine,
) -> None:
    """``z#zr`` — offer three Spy Drills + difficulty (agents only)."""
    player = session.player
    if player is None or engine.epf is None:
        return
    if not await engine.epf.is_agent(player.penguin_id):
        return
    offer = engine.epf.offer_spy_drills()
    await session.write(
        GetSpyDrillsPacket(
            drills_token=offer.drills_token(),
            difficulty=offer.difficulty,
            room_id=room_id_for(session, packet),
        )
    )


@waddle_router.on(WaddleAction.COMPLETE_SPY_DRILL)
async def complete_spy_drill(
    body: CompleteSpyDrillBody,
    packet: DecodedPacket,
    session: Session,
    engine: WorldEngine,
) -> None:
    """``z#zc`` — Spy Drills completion medal grant (cap 6; no outbound)."""
    del packet
    player = session.player
    if player is None or engine.epf is None:
        return
    try:
        await engine.epf.complete_spy_drill(player.penguin_id, body.medals)
    except EpfError:
        return


__all__ = [
    "complete_spy_drill",
    "get_spy_drills",
]
