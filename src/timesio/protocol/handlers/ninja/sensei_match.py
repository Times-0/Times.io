"""Join Sensei Card-Jitsu match stub (`z#jsen`)."""

from __future__ import annotations

from timesio.domain.card_jitsu import CardJitsuError
from timesio.domain.session import Session
from timesio.domain.world import WorldEngine
from timesio.enums import WaddleAction
from timesio.protocol.codec import DecodedPacket
from timesio.protocol.handlers.waddle.router import waddle_router


@waddle_router.on(WaddleAction.JOIN_SENSEI_MATCH)
async def join_sensei_match(
    packet: DecodedPacket,
    session: Session,
    engine: WorldEngine,
) -> None:
    """``z#jsen`` — classic (``951``) or Fire (``953``) Sensei; emit ``scard``."""
    del packet
    if session.player is None or engine.card_jitsu is None:
        return
    try:
        messages = await engine.card_jitsu.join_sensei_match(session)
    except CardJitsuError:
        return
    for message in messages:
        await session.write(message)


__all__ = ["join_sensei_match"]
