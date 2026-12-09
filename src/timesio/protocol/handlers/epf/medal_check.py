"""EPF medal-stamp check stub (`z#epfsf`) — registered on the waddle router."""

from __future__ import annotations

from timesio.domain.session import Session
from timesio.domain.world import WorldEngine
from timesio.enums import EpfMedalCheckCode, WaddleAction
from timesio.protocol.codec import DecodedPacket
from timesio.protocol.handlers.epf import CheckEpfMedalBody
from timesio.protocol.handlers.epf._room import room_id_for
from timesio.protocol.handlers.waddle.router import waddle_router
from timesio.protocol.packets import CheckEpfMedalPacket


@waddle_router.on(WaddleAction.CHECK_EPF_MEDAL)
async def check_epf_medal(
    body: CheckEpfMedalBody,
    packet: DecodedPacket,
    session: Session,
    engine: WorldEngine,
) -> None:
    """``z#epfsf`` — agent + stamp gate for medal awards (``naa`` / ``nem`` / ``ahm``)."""
    player = session.player
    if player is None or engine.epf is None:
        return
    has_stamp = False
    if engine.stamps is not None:
        has_stamp = await engine.stamps.has_stamp(player.penguin_id, body.stamp_id)
    code = await engine.epf.check_medal_stamp(
        player.penguin_id,
        body.stamp_id,
        has_stamp=has_stamp,
    )
    stamp_id = body.stamp_id if code is EpfMedalCheckCode.NO_EARNED_MEDAL else None
    await session.write(
        CheckEpfMedalPacket(
            code=code.value,
            stamp_id=stamp_id,
            room_id=room_id_for(session, packet),
        )
    )


__all__ = ["check_epf_medal"]
