"""User heartbeat (`u#h`)."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict

from timesio.domain.session import Session
from timesio.enums import UserAction
from timesio.protocol.codec import DecodedPacket
from timesio.protocol.handlers.user.router import user_router
from timesio.protocol.packets import HeartbeatPacket


class HeartbeatBody(BaseModel):
    """``u#h`` — room id comes from the XT room token when present."""

    model_config = ConfigDict(frozen=True)

    room_id: int = -1


@user_router.on(UserAction.HEARTBEAT)
async def heartbeat(
    body: HeartbeatBody,
    packet: DecodedPacket,
    session: Session,
) -> None:
    del packet
    await session.write(HeartbeatPacket(room_id=body.room_id))


__all__ = [
    "HeartbeatBody",
    "heartbeat",
]
