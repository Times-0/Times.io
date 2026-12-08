"""User-category handlers (`u#`) — in-room / presence XT (basics: heartbeat only)."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict

from timesio.domain.session import Session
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


@user_router.on(UserAction.HEARTBEAT)
async def heartbeat(
    body: HeartbeatBody,
    packet: DecodedPacket,
    session: Session,
) -> None:
    del packet
    await session.write(HeartbeatPacket(room_id=body.room_id))


__all__ = ["HeartbeatBody", "heartbeat", "user_router"]
