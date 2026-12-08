"""User-category (`u#`) package — heartbeat + in-room presence / speech actions.

Holds shared category body types and re-exports the public surface.
Per-opcode handlers register from sibling modules.

Opcode discovery (clean-room; no GPL Timeline copy):
MIT Houdini ``houdini/handlers/play/player.py`` — ``XTPacket('u', …)`` for
movement, emote, snowball, safe chat, mascot message, joke / stage / tour lines,
and follow-path. Emote / move / snowball already lived on main; this package
extends the remaining room-broadcast player-action surface. AS2 and AS3 share
the opcodes.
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


class SendMascotMessageBody(BaseModel):
    """``u#sma`` — mascot scripted-message id (mascot-gated)."""

    model_config = ConfigDict(frozen=True)

    message_id: int


class SendJokeBody(BaseModel):
    """``u#sj`` — joke id."""

    model_config = ConfigDict(frozen=True)

    joke_id: int


class SendStageLineBody(BaseModel):
    """``u#sl`` — stage line id."""

    model_config = ConfigDict(frozen=True)

    line_id: int


class SendTourGuideBody(BaseModel):
    """``u#sg`` — tour-guide message id."""

    model_config = ConfigDict(frozen=True)

    message_id: int


class FollowPathBody(BaseModel):
    """``u#followpath`` — path id."""

    model_config = ConfigDict(frozen=True)

    path_id: int


# Handlers import bodies from this package; load them after bodies are defined.
from timesio.protocol.handlers.user.follow_path import follow_path  # noqa: E402
from timesio.protocol.handlers.user.heartbeat import heartbeat  # noqa: E402
from timesio.protocol.handlers.user.mascot_message import (  # noqa: E402
    send_mascot_message,
)
from timesio.protocol.handlers.user.room_actions import (  # noqa: E402
    send_action,
    send_emote,
    send_frame,
    send_position,
    send_safe,
    send_snowball,
)
from timesio.protocol.handlers.user.scripted_speech import (  # noqa: E402
    send_joke,
    send_stage_line,
    send_tour_guide,
)

__all__ = [
    "FollowPathBody",
    "HeartbeatBody",
    "SendActionBody",
    "SendEmoteBody",
    "SendFrameBody",
    "SendJokeBody",
    "SendMascotMessageBody",
    "SendPositionBody",
    "SendSafeBody",
    "SendSnowballBody",
    "SendStageLineBody",
    "SendTourGuideBody",
    "follow_path",
    "heartbeat",
    "send_action",
    "send_emote",
    "send_frame",
    "send_joke",
    "send_mascot_message",
    "send_position",
    "send_safe",
    "send_snowball",
    "send_stage_line",
    "send_tour_guide",
    "user_router",
]
