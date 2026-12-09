"""Active-game entry (`z#jz`) — tables + Sled arena readiness."""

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
    """``z#jz`` — enter an active match from a seated lobby / arena.

    Table path (Find Four / Mancala / Card-Jitsu / Treasure Hunt): ``a#jt`` lobby
    → seat ack ``jz`` / roster ``uz`` / ``sz`` when both ready.

    Sled path (Ski Hill waddles ``100–103``): after waddle fill ``sw`` into arena
    ``999``, each seat sends ``jz`` → Timeline ``jz`` nick/color/tube + ``uz``;
    when the track is full → ``sz Sled``.
    """
    del packet
    player = session.player
    if player is None:
        return
    if player.table_id is not None and engine.tables is not None:
        result = await engine.tables.join_table_game(session)
        if isinstance(result, MatchError) and result.wire is not None:
            await session.write(result.wire.as_packet())
        return
    if engine.matches is None:
        return
    if engine.matches.match_of(player.penguin_id) is None:
        return
    waddle_result = await engine.matches.join_match_game(session)
    if isinstance(waddle_result, MatchError) and waddle_result.wire is not None:
        await session.write(waddle_result.wire.as_packet())


__all__ = ["join_table_game"]
