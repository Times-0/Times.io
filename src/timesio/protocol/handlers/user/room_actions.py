"""In-room presence handlers (`u#sp` / `sf` / `sa` / `se` / `ss` / `sb`)."""

from __future__ import annotations

from timesio.domain.session import Session
from timesio.domain.world import WorldEngine
from timesio.enums import ConnectionPhase, UserAction
from timesio.protocol.codec import DecodedPacket
from timesio.protocol.handlers.user import (
    SendActionBody,
    SendEmoteBody,
    SendFrameBody,
    SendPositionBody,
    SendSafeBody,
    SendSnowballBody,
)
from timesio.protocol.handlers.user.router import user_router


@user_router.on(UserAction.SEND_POSITION, phases=(ConnectionPhase.WORLD,))
async def send_position(
    body: SendPositionBody,
    packet: DecodedPacket,
    session: Session,
    engine: WorldEngine,
) -> None:
    del packet
    await engine.rooms.move(session, body.x, body.y)


@user_router.on(UserAction.SEND_FRAME, phases=(ConnectionPhase.WORLD,))
async def send_frame(
    body: SendFrameBody,
    packet: DecodedPacket,
    session: Session,
    engine: WorldEngine,
) -> None:
    del packet
    await engine.rooms.set_frame(session, body.frame)


@user_router.on(UserAction.SEND_ACTION, phases=(ConnectionPhase.WORLD,))
async def send_action(
    body: SendActionBody,
    packet: DecodedPacket,
    session: Session,
    engine: WorldEngine,
) -> None:
    del packet
    await engine.rooms.send_action(session, body.action_id)


@user_router.on(UserAction.SEND_EMOTE, phases=(ConnectionPhase.WORLD,))
async def send_emote(
    body: SendEmoteBody,
    packet: DecodedPacket,
    session: Session,
    engine: WorldEngine,
) -> None:
    del packet
    await engine.rooms.send_emote(session, body.emote_id)


@user_router.on(UserAction.SEND_SAFE, phases=(ConnectionPhase.WORLD,))
async def send_safe(
    body: SendSafeBody,
    packet: DecodedPacket,
    session: Session,
    engine: WorldEngine,
) -> None:
    del packet
    await engine.rooms.send_safe(session, body.safe_id)


@user_router.on(UserAction.SEND_SNOWBALL, phases=(ConnectionPhase.WORLD,))
async def send_snowball(
    body: SendSnowballBody,
    packet: DecodedPacket,
    session: Session,
    engine: WorldEngine,
) -> None:
    del packet
    await engine.rooms.send_snowball(session, body.x, body.y)


__all__ = [
    "send_action",
    "send_emote",
    "send_frame",
    "send_position",
    "send_safe",
    "send_snowball",
]
