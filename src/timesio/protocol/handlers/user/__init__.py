"""User-category handlers (`u#`) — heartbeat + in-room movement/emotes."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict

from timesio.domain.session import Session
from timesio.domain.world import WorldEngine
from timesio.enums import ConnectionPhase, UserAction, XtCategory
from timesio.protocol.codec import DecodedPacket
from timesio.protocol.packets import HeartbeatPacket
from timesio.protocol.router import PacketRouter

user_router = PacketRouter(
    prefix=XtCategory.USER,
    phases=(ConnectionPhase.WORLD_PRE_JS, ConnectionPhase.WORLD),
)


class HeartbeatBody(BaseModel):
    """``u#h`` — room id comes from the XT room token when present."""

    model_config = ConfigDict(frozen=True)

    room_id: int = -1


class SendPositionBody(BaseModel):
    """``u#sp`` — x, y."""

    model_config = ConfigDict(frozen=True)

    x: int
    y: int


class SendFrameBody(BaseModel):
    """``u#sf`` — frame id."""

    model_config = ConfigDict(frozen=True)

    frame: int


class SendActionBody(BaseModel):
    """``u#sa`` — action id."""

    model_config = ConfigDict(frozen=True)

    action_id: int


class SendEmoteBody(BaseModel):
    """``u#se`` — emote id."""

    model_config = ConfigDict(frozen=True)

    emote_id: int


class SendSafeBody(BaseModel):
    """``u#ss`` — safe-message id."""

    model_config = ConfigDict(frozen=True)

    safe_id: int


class SendSnowballBody(BaseModel):
    """``u#sb`` — target x, y."""

    model_config = ConfigDict(frozen=True)

    x: int
    y: int


@user_router.on(UserAction.HEARTBEAT)
async def heartbeat(
    body: HeartbeatBody,
    packet: DecodedPacket,
    session: Session,
) -> None:
    del packet
    await session.write(HeartbeatPacket(room_id=body.room_id))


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
    "HeartbeatBody",
    "SendActionBody",
    "SendEmoteBody",
    "SendFrameBody",
    "SendPositionBody",
    "SendSafeBody",
    "SendSnowballBody",
    "heartbeat",
    "send_action",
    "send_emote",
    "send_frame",
    "send_position",
    "send_safe",
    "send_snowball",
    "user_router",
]
