"""``u#h`` heartbeat handler (allowed before ``j#js``)."""

from __future__ import annotations

from timesio.domain.session import Session
from timesio.enums import UserAction
from timesio.protocol.codec import DecodedPacket
from timesio.protocol.handlers.user import HeartbeatBody
from timesio.protocol.handlers.user.router import user_router
from timesio.protocol.packets import HeartbeatPacket


@user_router.on(UserAction.HEARTBEAT)
async def heartbeat(
    body: HeartbeatBody,
    packet: DecodedPacket,
    session: Session,
) -> None:
    del packet
    await session.write(HeartbeatPacket(room_id=body.room_id))


__all__ = ["heartbeat"]
