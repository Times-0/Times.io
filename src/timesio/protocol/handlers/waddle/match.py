"""Active-match waddle handlers (`z#gz` / `zm`)."""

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


@waddle_router.on(WaddleAction.GET_GAME)
async def get_game(
    packet: DecodedPacket,
    session: Session,
    engine: WorldEngine,
) -> None:
    del packet
    if engine.matches is None:
        return
    result = await engine.matches.get_game_state(session)
    if isinstance(result, MatchError) and result.wire is not None:
        await session.write(result.wire.as_packet())


@waddle_router.on(WaddleAction.SEND_MOVE)
async def send_move(
    body: SendMoveBody,
    packet: DecodedPacket,
    session: Session,
    engine: WorldEngine,
) -> None:
    """``z#zm`` — join remaining args so Card-Jitsu ``pick|<el>|<val>|<color>`` fits one token."""
    if engine.matches is None:
        return
    tokens = [str(arg) for arg in packet.args] if packet.args else [body.move]
    move = "|".join(tokens) if tokens else body.move
    result = await engine.matches.apply_move(session, move)
    if isinstance(result, MatchError) and result.wire is not None:
        await session.write(result.wire.as_packet())


__all__ = [
    "SendMoveBody",
    "get_game",
    "send_move",
]
