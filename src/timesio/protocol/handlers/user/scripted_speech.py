"""Scripted speech handlers (`u#sj` / `u#sl` / `u#sg`)."""

from __future__ import annotations

from timesio.domain.session import Session
from timesio.domain.world import WorldEngine
from timesio.enums import ConnectionPhase, UserAction
from timesio.protocol.codec import DecodedPacket
from timesio.protocol.handlers.user import (
    SendJokeBody,
    SendStageLineBody,
    SendTourGuideBody,
)
from timesio.protocol.handlers.user.router import user_router


@user_router.on(UserAction.SEND_JOKE, phases=(ConnectionPhase.WORLD,))
async def send_joke(
    body: SendJokeBody,
    packet: DecodedPacket,
    session: Session,
    engine: WorldEngine,
) -> None:
    """``u#sj`` — room broadcast ``sj`` (joke id)."""
    del packet
    await engine.rooms.send_joke(session, body.joke_id)


@user_router.on(UserAction.SEND_STAGE_LINE, phases=(ConnectionPhase.WORLD,))
async def send_stage_line(
    body: SendStageLineBody,
    packet: DecodedPacket,
    session: Session,
    engine: WorldEngine,
) -> None:
    """``u#sl`` — room broadcast ``sl`` (stage line id)."""
    del packet
    await engine.rooms.send_stage_line(session, body.line_id)


@user_router.on(UserAction.SEND_TOUR_GUIDE, phases=(ConnectionPhase.WORLD,))
async def send_tour_guide(
    body: SendTourGuideBody,
    packet: DecodedPacket,
    session: Session,
    engine: WorldEngine,
) -> None:
    """``u#sg`` — room broadcast ``sg`` (tour-guide message id)."""
    del packet
    await engine.rooms.send_tour_guide(session, body.message_id)


__all__ = [
    "send_joke",
    "send_stage_line",
    "send_tour_guide",
]
