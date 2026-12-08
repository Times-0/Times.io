"""Message-category handlers (`m#`) — room chat."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict

from timesio.domain.session import Session
from timesio.domain.world import WorldEngine
from timesio.enums import ConnectionPhase, MessageAction, XtCategory
from timesio.protocol.codec import DecodedPacket
from timesio.protocol.router import PacketRouter

message_router = PacketRouter(
    prefix=XtCategory.MESSAGE,
    phases=(ConnectionPhase.WORLD,),
)


class SendMessageBody(BaseModel):
    """``m#sm`` args: claiming penguin id + message text."""

    model_config = ConfigDict(frozen=True)

    penguin_id: int
    text: str = ""


@message_router.on(MessageAction.SEND_MESSAGE)
async def send_message(
    body: SendMessageBody,
    packet: DecodedPacket,
    session: Session,
    engine: WorldEngine,
) -> None:
    del packet
    if engine.chat is None:
        return
    await engine.chat.say(session, body.penguin_id, body.text)


__all__ = [
    "SendMessageBody",
    "message_router",
    "send_message",
]
