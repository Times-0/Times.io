"""Message-category handlers (`m#`) — room chat.

Shared category types/helpers live here; per-opcode handlers stay in sibling modules.
"""

from __future__ import annotations

from timesio.protocol.handlers.message.chat import SendMessageBody, send_message
from timesio.protocol.handlers.message.router import message_router

__all__ = [
    "SendMessageBody",
    "message_router",
    "send_message",
]
