"""Get Card-Jitsu cards handler (`ni#gcd`)."""

from __future__ import annotations

from timesio.domain.ninja import cards_payload
from timesio.domain.session import Session
from timesio.domain.world import WorldEngine
from timesio.enums import NinjaAction
from timesio.protocol.codec import DecodedPacket
from timesio.protocol.handlers.ninja._room import room_id_for
from timesio.protocol.handlers.ninja.router import ninja_router
from timesio.protocol.packets import GetNinjaCardsPacket


@ninja_router.on(NinjaAction.GET_CARDS)
async def get_cards(
    packet: DecodedPacket,
    session: Session,
    engine: WorldEngine,
) -> None:
    """``ni#gcd`` — list owned Card-Jitsu card stacks for Sensei entry."""
    player = session.player
    if player is None or engine.ninja is None:
        return
    cards = await engine.ninja.list_cards(player.penguin_id)
    await session.write(
        GetNinjaCardsPacket(
            cards=cards_payload(cards),
            room_id=room_id_for(session, packet),
        )
    )


__all__ = ["get_cards"]
