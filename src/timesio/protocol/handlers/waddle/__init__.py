"""Waddle-category handlers (`z#`) — join/leave/list + stub match moves."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict

from timesio.domain.session import Session
from timesio.domain.world import WorldEngine
from timesio.enums import ConnectionPhase, WaddleAction, XtCategory
from timesio.errors import MatchError
from timesio.protocol.codec import DecodedPacket
from timesio.protocol.router import PacketRouter

waddle_router = PacketRouter(
    prefix=XtCategory.WADDLE,
    phases=(ConnectionPhase.WORLD,),
)


class JoinWaddleBody(BaseModel):
    """``z#jw`` args: waddle id."""

    model_config = ConfigDict(frozen=True)

    waddle_id: int


class GetWaddleBody(BaseModel):
    """``z#gw`` args: waddle id."""

    model_config = ConfigDict(frozen=True)

    waddle_id: int


class SendMoveBody(BaseModel):
    """``z#zm`` args: move token (stub rules interpret as points)."""

    model_config = ConfigDict(frozen=True)

    move: str


@waddle_router.on(WaddleAction.JOIN_WADDLE)
async def join_waddle(
    body: JoinWaddleBody,
    packet: DecodedPacket,
    session: Session,
    engine: WorldEngine,
) -> None:
    del packet
    if engine.matches is None:
        return
    result = await engine.matches.join_waddle(session, body.waddle_id)
    if isinstance(result, MatchError) and result.wire is not None:
        await session.write(result.wire.as_packet())


@waddle_router.on(WaddleAction.LEAVE_WADDLE)
async def leave_waddle(
    packet: DecodedPacket,
    session: Session,
    engine: WorldEngine,
) -> None:
    del packet
    if engine.matches is None:
        return
    result = await engine.matches.leave_waddle(session)
    if isinstance(result, MatchError) and result.wire is not None:
        await session.write(result.wire.as_packet())


@waddle_router.on(WaddleAction.GET_WADDLE)
async def get_waddle(
    body: GetWaddleBody,
    packet: DecodedPacket,
    session: Session,
    engine: WorldEngine,
) -> None:
    del packet
    if engine.matches is None:
        return
    result = await engine.matches.get_waddle(session, body.waddle_id)
    if isinstance(result, MatchError) and result.wire is not None:
        await session.write(result.wire.as_packet())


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
    del packet
    if engine.matches is None:
        return
    result = await engine.matches.apply_move(session, body.move)
    if isinstance(result, MatchError) and result.wire is not None:
        await session.write(result.wire.as_packet())


__all__ = [
    "GetWaddleBody",
    "JoinWaddleBody",
    "SendMoveBody",
    "get_game",
    "get_waddle",
    "join_waddle",
    "leave_waddle",
    "send_move",
    "waddle_router",
]
