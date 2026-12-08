"""Moderator kick handler (`o#k`)."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field

from timesio.domain.session import Session
from timesio.domain.world import WorldEngine
from timesio.enums import ModerationToolAction
from timesio.protocol.codec import DecodedPacket
from timesio.protocol.handlers.moderation.router import moderation_router


class KickBody(BaseModel):
    """``o#k`` args: target penguin id."""

    model_config = ConfigDict(frozen=True)

    target_id: int = Field(ge=1)


@moderation_router.on(ModerationToolAction.KICK)
async def kick_player(
    body: KickBody,
    packet: DecodedPacket,
    session: Session,
    engine: WorldEngine,
) -> None:
    del packet
    if engine.mod_tools is None:
        return
    await engine.mod_tools.kick(session, body.target_id)


__all__ = [
    "KickBody",
    "kick_player",
]
