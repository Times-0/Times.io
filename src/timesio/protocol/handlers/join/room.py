"""Join-room handlers (`j#jr`)."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict

from timesio.domain.session import Session
from timesio.domain.world import WorldEngine
from timesio.enums import JoinAction
from timesio.errors import WireError
from timesio.protocol.codec import DecodedPacket
from timesio.protocol.handlers.join.router import join_router


class JoinRoomBody(BaseModel):
    """``j#jr`` args: x, y, room external id."""

    model_config = ConfigDict(frozen=True)

    x: int = 0
    y: int = 0
    ext_id: int


@join_router.on(JoinAction.JOIN_ROOM)
async def join_room(
    body: JoinRoomBody,
    packet: DecodedPacket,
    session: Session,
    engine: WorldEngine,
) -> None:
    del packet
    if session.player is None:
        await session.write(WireError.LOGIN_FAIL.as_packet())
        return
    result = await engine.rooms.join(session, body.ext_id, x=body.x, y=body.y)
    if isinstance(result, WireError):
        await session.write(engine.rooms.error_message(result))


__all__ = [
    "JoinRoomBody",
    "join_room",
]
