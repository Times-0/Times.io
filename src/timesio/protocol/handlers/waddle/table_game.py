"""Table active-game entry (`z#jz`) — Find Four / Mancala / Card-Jitsu / Treasure Hunt."""

from __future__ import annotations

from timesio.domain.session import Session
from timesio.domain.world import WorldEngine
from timesio.enums import WaddleAction
from timesio.errors import MatchError
from timesio.protocol.codec import DecodedPacket
from timesio.protocol.handlers.waddle.router import waddle_router


@waddle_router.on(WaddleAction.JOIN_TABLE_GAME)
async def join_table_game(
    packet: DecodedPacket,
    session: Session,
    engine: WorldEngine,
) -> None:
    """``z#jz`` — enter the active table game from a seated ``a#jt`` lobby.

    Clean-room: Timeline table ``joinGame`` + MIT Houdini Connect Four ``jz``
    (seat ack ``jz``, roster ``uz``, start ``sz`` when both ready).
    """
    del packet
    if engine.tables is None or session.player is None:
        return
    if session.player.table_id is None:
        return
    result = await engine.tables.join_table_game(session)
    if isinstance(result, MatchError) and result.wire is not None:
        await session.write(result.wire.as_packet())


__all__ = ["join_table_game"]
