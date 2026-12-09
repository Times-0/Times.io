"""Card-Jitsu matchmaking stubs (`z#jmm` / `z#lmm`).

Registers on :data:`~timesio.protocol.handlers.waddle.router.waddle_router`
(same thin pattern as EPF Spy Drills siblings on ``z#``).
"""

from __future__ import annotations

from timesio.domain.card_jitsu import CardJitsuError
from timesio.domain.session import Session
from timesio.domain.world import WorldEngine
from timesio.enums import WaddleAction
from timesio.protocol.codec import DecodedPacket
from timesio.protocol.handlers.waddle.router import waddle_router
from timesio.protocol.packets import StartCardMatchPacket


@waddle_router.on(WaddleAction.JOIN_CARD_MATCHMAKING)
async def join_card_matchmaking(
    packet: DecodedPacket,
    session: Session,
    engine: WorldEngine,
) -> None:
    """``z#jmm`` — enqueue for Card-Jitsu; emit ``jmm`` / ``tmm`` / ``scard``."""
    del packet
    if session.player is None or engine.card_jitsu is None:
        return
    try:
        messages = await engine.card_jitsu.join_matchmaking(session)
    except CardJitsuError:
        return
    for message in messages:
        # ``scard`` for matched peers is already written inside the service.
        if isinstance(message, StartCardMatchPacket):
            continue
        await session.write(message)


@waddle_router.on(WaddleAction.LEAVE_CARD_MATCHMAKING)
async def leave_card_matchmaking(
    packet: DecodedPacket,
    session: Session,
    engine: WorldEngine,
) -> None:
    """``z#lmm`` — leave Card-Jitsu matchmaking (silent)."""
    del packet
    if session.player is None or engine.card_jitsu is None:
        return
    await engine.card_jitsu.leave_matchmaking(session)


__all__ = [
    "join_card_matchmaking",
    "leave_card_matchmaking",
]
