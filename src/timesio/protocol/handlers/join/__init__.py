"""Join-category handlers (`j#`) — server / room / igloo join spine."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict

from timesio.domain.player import PlayerRuntime
from timesio.domain.session import Session
from timesio.domain.world import WorldEngine
from timesio.enums import ConnectionPhase, JoinAction, XtCategory
from timesio.errors import WireError
from timesio.protocol.adapters.sniff import sniff_capability
from timesio.protocol.codec import DecodedPacket
from timesio.protocol.router import PacketRouter

join_router = PacketRouter(
    prefix=XtCategory.JOIN,
    phases=(ConnectionPhase.WORLD_PRE_JS, ConnectionPhase.WORLD),
)


class JoinServerBody(BaseModel):
    """``j#js`` args: penguin id + optional confirm token."""

    model_config = ConfigDict(frozen=True)

    penguin_id: int = 1
    confirm_token: str = ""


class JoinRoomBody(BaseModel):
    """``j#jr`` args: x, y, room external id."""

    model_config = ConfigDict(frozen=True)

    x: int = 0
    y: int = 0
    ext_id: int


@join_router.on(JoinAction.JOIN_SERVER)
async def join_server(
    body: JoinServerBody,
    packet: DecodedPacket,
    session: Session,
    engine: WorldEngine,
) -> None:
    del packet  # available for raw-arg escape; spine uses typed body
    if session.player is None:
        nickname = f"p{body.penguin_id}"
        player = PlayerRuntime(
            penguin_id=body.penguin_id,
            nickname=nickname,
            capability=sniff_capability(nickname),
        )
        err = await engine.attach_session(session, player)
        if err is not None:
            await session.write(err)
            return
    await engine.join_server(session)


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
    "JoinServerBody",
    "join_room",
    "join_router",
    "join_server",
]
