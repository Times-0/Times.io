"""Moderation-tool handlers (`o#`) — kick / mute."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field

from timesio.domain.session import Session
from timesio.domain.world import WorldEngine
from timesio.enums import ConnectionPhase, ModerationToolAction, XtCategory
from timesio.protocol.codec import DecodedPacket
from timesio.protocol.router import PacketRouter

moderation_router = PacketRouter(
    prefix=XtCategory.MODERATION,
    phases=(ConnectionPhase.WORLD,),
)


class KickBody(BaseModel):
    """``o#k`` args: target penguin id."""

    model_config = ConfigDict(frozen=True)

    target_id: int = Field(ge=1)


class MuteBody(BaseModel):
    """``o#m`` args: target penguin id."""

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


@moderation_router.on(ModerationToolAction.MUTE)
async def mute_player(
    body: MuteBody,
    packet: DecodedPacket,
    session: Session,
    engine: WorldEngine,
) -> None:
    del packet
    if engine.mod_tools is None:
        return
    await engine.mod_tools.mute(session, body.target_id)


__all__ = [
    "KickBody",
    "MuteBody",
    "kick_player",
    "moderation_router",
    "mute_player",
]
