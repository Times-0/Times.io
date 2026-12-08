"""Waddle lobby handlers (`z#jw` / `lw` / `gw`)."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict

from timesio.domain.session import Session
from timesio.domain.world import WorldEngine
from timesio.enums import WaddleAction
from timesio.errors import MatchError
from timesio.protocol.codec import DecodedPacket
from timesio.protocol.handlers.waddle.router import waddle_router


class JoinWaddleBody(BaseModel):
    """``z#jw`` args: waddle id."""

    model_config = ConfigDict(frozen=True)

    waddle_id: int


class GetWaddleBody(BaseModel):
    """``z#gw`` args: waddle id."""

    model_config = ConfigDict(frozen=True)

    waddle_id: int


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


__all__ = [
    "GetWaddleBody",
    "JoinWaddleBody",
    "get_waddle",
    "join_waddle",
    "leave_waddle",
]
