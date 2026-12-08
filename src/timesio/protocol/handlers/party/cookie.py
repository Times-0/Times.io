"""Get party cookie handler (`party#partycookie`)."""

from __future__ import annotations

from timesio.domain.session import Session
from timesio.domain.world import WorldEngine
from timesio.enums import PartyAction
from timesio.protocol.codec import DecodedPacket
from timesio.protocol.handlers.party.router import party_router


@party_router.on(PartyAction.GET_PARTY_COOKIE)
async def get_party_cookie(
    packet: DecodedPacket,
    session: Session,
    engine: WorldEngine,
) -> None:
    """``party#partycookie`` — load or create the event cookie JSON."""
    del packet
    if session.player is None or engine.party is None:
        return
    await engine.party.get_cookie(session)


__all__ = ["get_party_cookie"]
