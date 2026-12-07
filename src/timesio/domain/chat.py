"""Chat channel stub — implement after world/room foundation is solid."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass
class ChatService:
    """Placeholder. Commands fork + moderation port land in a later PR."""

    enabled: bool = False

    async def say(self, penguin_id: int, text: str) -> None:
        raise NotImplementedError("chat is deferred until world/room is complete")
