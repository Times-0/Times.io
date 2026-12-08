"""Typed XT handlers (Pydantic bodies + injected Session / WorldEngine)."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict

from timesio.domain.player import PlayerRuntime
from timesio.domain.session import Session
from timesio.domain.world import WorldEngine
from timesio.enums import ConnectionPhase
from timesio.errors import WireError
from timesio.protocol.adapters.sniff import sniff_capability
from timesio.protocol.packets import HeartbeatPacket
from timesio.protocol.router import PacketRouter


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


class HeartbeatBody(BaseModel):
    """``u#h`` — room id comes from the XT room token when present."""

    model_config = ConfigDict(frozen=True)

    room_id: int = -1


def build_world_router() -> PacketRouter:
    """World-phase router with join-server / join-room / heartbeat handlers."""
    router = PacketRouter()

    async def join_server(
        body: JoinServerBody,
        session: Session,
        engine: WorldEngine,
    ) -> None:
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

    async def join_room(
        body: JoinRoomBody,
        session: Session,
        engine: WorldEngine,
    ) -> None:
        if session.player is None:
            await session.write(WireError.LOGIN_FAIL.as_packet())
            return
        result = await engine.rooms.join(session, body.ext_id, x=body.x, y=body.y)
        if isinstance(result, WireError):
            await session.write(engine.rooms.error_message(result))

    async def heartbeat(body: HeartbeatBody, session: Session) -> None:
        await session.write(HeartbeatPacket(room_id=body.room_id))

    for phase in (ConnectionPhase.WORLD_PRE_JS, ConnectionPhase.WORLD):
        router.register(phase, "j#js", join_server)
        router.register(phase, "j#jr", join_room)
        router.register(phase, "u#h", heartbeat)

    return router
