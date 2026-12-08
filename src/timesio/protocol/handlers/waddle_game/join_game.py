"""Join-game / match-entry handler (`w#jx`)."""

from __future__ import annotations

from timesio.domain.session import Session
from timesio.domain.world import WorldEngine
from timesio.enums import WaddleGameAction
from timesio.errors import MatchError
from timesio.protocol.codec import DecodedPacket
from timesio.protocol.handlers.waddle_game import JoinGameBody
from timesio.protocol.handlers.waddle_game.router import waddle_game_router


@waddle_game_router.on(WaddleGameAction.JOIN_GAME)
async def join_game(
    body: JoinGameBody,
    packet: DecodedPacket,
    session: Session,
    engine: WorldEngine,
) -> None:
    """``w#jx`` — seat into a room waddle (or ack when already in that match)."""
    del packet
    if engine.matches is None or session.player is None:
        return
    result = await engine.matches.join_game(session, body.room_ext_id, body.waddle_id)
    if isinstance(result, MatchError) and result.wire is not None:
        await session.write(result.wire.as_packet())


__all__ = ["join_game"]
