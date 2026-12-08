"""Client-requested coin sync (`r#gtc`)."""

from __future__ import annotations

from timesio.domain.session import Session
from timesio.domain.world import WorldEngine
from timesio.enums import RefreshAction
from timesio.protocol.codec import DecodedPacket
from timesio.protocol.handlers.refresh.router import refresh_router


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


__all__ = ["get_coins"]
