"""Spy-phone open handler (`f#spy`)."""

from __future__ import annotations

from timesio.domain.session import Session
from timesio.domain.world import WorldEngine
from timesio.enums import EpfAction
from timesio.protocol.codec import DecodedPacket
from timesio.protocol.handlers.epf.router import epf_router
from timesio.protocol.packets import SpyPhonePacket


def _room_id(session: Session, packet: DecodedPacket) -> int:
    if packet.room_id is not None:
        return packet.room_id
    if session.player is not None and session.player.room_id is not None:
        return session.player.room_id
    return -1


@epf_router.on(EpfAction.SPY_PHONE)
async def open_spy_phone(
    packet: DecodedPacket,
    session: Session,
    engine: WorldEngine,
) -> None:
    """``f#spy`` — acknowledge spy-phone UI open for agents."""
    player = session.player
    if player is None or engine.epf is None:
        return
    state = await engine.epf.get_agent(player.penguin_id)
    if not state.is_agent:
        return
    player.is_agent = True
    await session.write(
        SpyPhonePacket(
            ready=1,
            room_id=_room_id(session, packet),
        )
    )


__all__ = ["open_spy_phone"]
