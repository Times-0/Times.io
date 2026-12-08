"""Party-category handlers (`party#`) — cookie state + quest progress.

Shared category body types live here; per-opcode handlers stay in sibling modules.

Opcode discovery (clean-room; no GPL Timeline copy):
MIT Houdini ``XTPacket('party', 'partycookie'|'msgviewed'|'qcmsgviewed'|
'qtaskcomplete'|'qtupdate')``. Party *rooms* join via ``j#jr``; this package is
the event cookie / quest state surface. AS2 and AS3 share the opcodes.
"""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field

from timesio.domain.party import (
    COMMUNICATOR_MSG_LEN,
    MSG_VIEWED_LEN,
    QUEST_TASK_LEN,
)
from timesio.protocol.handlers.party.router import party_router


class MessageViewedBody(BaseModel):
    """``party#msgviewed`` args: message index in ``msgViewedArray``."""

    model_config = ConfigDict(frozen=True)

    message_index: int = Field(ge=0, lt=MSG_VIEWED_LEN)


class CommunicatorMessageViewedBody(BaseModel):
    """``party#qcmsgviewed`` args: index in ``communicatorMsgArray``."""

    model_config = ConfigDict(frozen=True)

    message_index: int = Field(ge=0, lt=COMMUNICATOR_MSG_LEN)


class QuestTaskCompleteBody(BaseModel):
    """``party#qtaskcomplete`` args: quest task index."""

    model_config = ConfigDict(frozen=True)

    task_index: int = Field(ge=0, lt=QUEST_TASK_LEN)


class QuestTaskUpdateBody(BaseModel):
    """``party#qtupdate`` args: requested coin grant (server-capped)."""

    model_config = ConfigDict(frozen=True)

    coins: int = Field(ge=0)


# Handlers import bodies from this package; load them after bodies are defined.
from timesio.protocol.handlers.party.cookie import get_party_cookie  # noqa: E402
from timesio.protocol.handlers.party.messages import (  # noqa: E402
    mark_communicator_message_viewed,
    mark_message_viewed,
)
from timesio.protocol.handlers.party.quests import (  # noqa: E402
    complete_quest_task,
    quest_task_update,
)

__all__ = [
    "CommunicatorMessageViewedBody",
    "MessageViewedBody",
    "QuestTaskCompleteBody",
    "QuestTaskUpdateBody",
    "complete_quest_task",
    "get_party_cookie",
    "mark_communicator_message_viewed",
    "mark_message_viewed",
    "party_router",
    "quest_task_update",
]
