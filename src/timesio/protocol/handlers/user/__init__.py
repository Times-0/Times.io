"""User-category (`u#`) package — heartbeat + in-room presence actions.

Holds shared category body types and re-exports the public surface.
Per-opcode handlers register from sibling modules.
"""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict

from timesio.protocol.handlers.user.router import user_router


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


# Handlers import bodies from this package; load them after bodies are defined.
from timesio.protocol.handlers.user.heartbeat import heartbeat  # noqa: E402
from timesio.protocol.handlers.user.room_actions import (  # noqa: E402
    send_action,
    send_emote,
    send_frame,
    send_position,
    send_safe,
    send_snowball,
)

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
