"""Field-ops handlers (`f#epfgf` / `f#epfsf`)."""

from __future__ import annotations

from timesio.domain.epf import EpfError
from timesio.domain.session import Session
from timesio.domain.world import WorldEngine
from timesio.enums import EpfAction
from timesio.protocol.codec import DecodedPacket
from timesio.protocol.handlers.epf import SetFieldOpStatusBody
from timesio.protocol.handlers.epf.router import epf_router
from timesio.protocol.packets import GetFieldOpStatusPacket, SetFieldOpStatusPacket


def _room_id(session: Session, packet: DecodedPacket) -> int:
    if packet.room_id is not None:
        return packet.room_id
    if session.player is not None and session.player.room_id is not None:
        return session.player.room_id
    return -1


@epf_router.on(EpfAction.GET_FIELD_OP_STATUS)
async def get_field_op_status(
    packet: DecodedPacket,
    session: Session,
    engine: WorldEngine,
) -> None:
    """``f#epfgf`` — weekly field-op progress (Monday reset)."""
    player = session.player
    if player is None or engine.epf is None:
        return
    status = await engine.epf.get_field_op_status(player.penguin_id)
    await session.write(
        GetFieldOpStatusPacket(
            status=int(status),
            room_id=_room_id(session, packet),
        )
    )


@epf_router.on(EpfAction.SET_FIELD_OP_STATUS)
async def set_field_op_status(
    body: SetFieldOpStatusBody,
    packet: DecodedPacket,
    session: Session,
    engine: WorldEngine,
) -> None:
    """``f#epfsf`` — advance field-op by one step; medals on completion."""
    player = session.player
    if player is None or engine.epf is None:
        return
    try:
        result = await engine.epf.set_field_op_status(
            player.penguin_id,
            body.status,
        )
    except EpfError:
        return
    await session.write(
        SetFieldOpStatusPacket(
            status=int(result.state.field_op_status),
            room_id=_room_id(session, packet),
        )
    )


__all__ = ["get_field_op_status", "set_field_op_status"]
