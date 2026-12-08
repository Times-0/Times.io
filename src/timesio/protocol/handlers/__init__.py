"""World handler mounts — manual ``include_router``, no auto-discovery."""

from __future__ import annotations

from timesio.protocol.handlers.join import JoinRoomBody, JoinServerBody, join_router
from timesio.protocol.handlers.message import SendMessageBody, message_router, send_message
from timesio.protocol.handlers.user import (
    HeartbeatBody,
    SendActionBody,
    SendEmoteBody,
    SendFrameBody,
    SendPositionBody,
    SendSafeBody,
    SendSnowballBody,
    user_router,
)
from timesio.protocol.router import PacketRouter


def build_world_router() -> PacketRouter:
    """Compose the world gateway router from category routers (explicit mounts)."""
    world_router = PacketRouter()
    world_router.include_router(join_router)
    world_router.include_router(user_router)
    world_router.include_router(message_router)
    return world_router


__all__ = [
    "HeartbeatBody",
    "JoinRoomBody",
    "JoinServerBody",
    "SendActionBody",
    "SendEmoteBody",
    "SendFrameBody",
    "SendMessageBody",
    "SendPositionBody",
    "SendSafeBody",
    "SendSnowballBody",
    "build_world_router",
    "join_router",
    "message_router",
    "send_message",
    "user_router",
]
