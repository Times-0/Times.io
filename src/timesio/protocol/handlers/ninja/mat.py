"""Igloo / Dojo Card-Jitsu mat ensure stub (`z#gwcj`)."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field

from timesio.domain.card_jitsu import (
    CARD_JITSU_MAT_WADDLE_MAX,
    CARD_JITSU_MAT_WADDLE_MIN,
)
from timesio.domain.session import Session
from timesio.domain.world import WorldEngine
from timesio.enums import WaddleAction
from timesio.protocol.codec import DecodedPacket
from timesio.protocol.handlers.waddle.router import waddle_router


class GetCardJitsuMatBody(BaseModel):
    """``z#gwcj`` args: temporary igloo mat waddle id (clamped 200–300)."""

    model_config = ConfigDict(frozen=True)

    waddle_id: int = Field(ge=1)


@waddle_router.on(WaddleAction.GET_CARD_JITSU_MAT)
async def get_card_jitsu_mat(
    body: GetCardJitsuMatBody,
    packet: DecodedPacket,
    session: Session,
    engine: WorldEngine,
) -> None:
    """``z#gwcj`` — ensure a Card-Jitsu mat waddle exists in the current room."""
    del packet
    if session.player is None or engine.card_jitsu is None:
        return
    room = engine.rooms.room_of(session.player.penguin_id)
    if room is None:
        return
    clamped = max(
        CARD_JITSU_MAT_WADDLE_MIN,
        min(CARD_JITSU_MAT_WADDLE_MAX, body.waddle_id),
    )
    engine.card_jitsu.ensure_card_mat(waddle_id=clamped, room_ext_id=room.ext_id)


__all__ = [
    "GetCardJitsuMatBody",
    "get_card_jitsu_mat",
]
