"""Active-match waddle / table handlers (`z#gz` / `zm`)."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict

from timesio.domain.session import Session
from timesio.domain.world import WorldEngine
from timesio.enums import WaddleAction
from timesio.errors import MatchError
from timesio.protocol.codec import DecodedPacket
from timesio.protocol.handlers.waddle.router import waddle_router


class SendMoveBody(BaseModel):
    """``z#zm`` args: move token (stub rules interpret as points)."""

    model_config = ConfigDict(frozen=True)

    move: str


def _at_table_match(session: Session, engine: WorldEngine) -> bool:
    player = session.player
    return (
        player is not None
        and player.table_id is not None
        and engine.tables is not None
        and engine.tables.table_of(player.penguin_id) is not None
    )


@waddle_router.on(WaddleAction.GET_GAME)
async def get_game(
    packet: DecodedPacket,
    session: Session,
    engine: WorldEngine,
) -> None:
    del packet
    if _at_table_match(session, engine):
        assert engine.tables is not None
        table_state = await engine.tables.get_game_state(session)
        if isinstance(table_state, MatchError) and table_state.wire is not None:
            await session.write(table_state.wire.as_packet())
        return
    if engine.matches is None:
        return
    waddle_state = await engine.matches.get_game_state(session)
    if isinstance(waddle_state, MatchError) and waddle_state.wire is not None:
        await session.write(waddle_state.wire.as_packet())


@waddle_router.on(WaddleAction.SEND_MOVE)
async def send_move(
    body: SendMoveBody,
    packet: DecodedPacket,
    session: Session,
    engine: WorldEngine,
) -> None:
    """``z#zm`` — join remaining args so Card-Jitsu / Find Four multi-token moves fit."""
    tokens = [str(arg) for arg in packet.args] if packet.args else [body.move]
    move = "|".join(tokens) if tokens else body.move
    if _at_table_match(session, engine):
        assert engine.tables is not None
        table_move = await engine.tables.apply_move(session, move)
        if isinstance(table_move, MatchError) and table_move.wire is not None:
            await session.write(table_move.wire.as_packet())
        return
    if engine.matches is None:
        return
    waddle_move = await engine.matches.apply_move(session, move)
    if isinstance(waddle_move, MatchError) and waddle_move.wire is not None:
        await session.write(waddle_move.wire.as_packet())


__all__ = [
    "SendMoveBody",
    "get_game",
    "send_move",
]
