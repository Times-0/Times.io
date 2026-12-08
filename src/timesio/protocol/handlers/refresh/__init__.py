"""Refresh-category handlers (`r#`) — client-requested coin sync."""

from __future__ import annotations

from timesio.domain.session import Session
from timesio.domain.world import WorldEngine
from timesio.enums import ConnectionPhase, RefreshAction, XtCategory
from timesio.protocol.codec import DecodedPacket
from timesio.protocol.router import PacketRouter

refresh_router = PacketRouter(
    prefix=XtCategory.REFRESH,
    phases=(ConnectionPhase.WORLD,),
)


@refresh_router.on(RefreshAction.GET_COINS)
async def get_coins(
    packet: DecodedPacket,
    session: Session,
    engine: WorldEngine,
) -> None:
    """``r#gtc`` → push current balance via ``GetCoinsPacket``."""
    del packet
    player = session.player
    if player is None or engine.economy is None:
        return
    await engine.economy.push_balance(player.penguin_id)


__all__ = [
    "get_coins",
    "refresh_router",
]
