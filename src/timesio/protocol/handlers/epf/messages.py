"""EPF COM message handler (`f#epfgm`)."""

from __future__ import annotations

from timesio.domain.session import Session
from timesio.domain.world import WorldEngine
from timesio.enums import EpfAction
from timesio.protocol.codec import DecodedPacket
from timesio.protocol.handlers.epf.router import epf_router
from timesio.protocol.packets import GetEpfMessagesPacket


def _room_id(session: Session, packet: DecodedPacket) -> int:
    if packet.room_id is not None:
        return packet.room_id
    if session.player is not None and session.player.room_id is not None:
        return session.player.room_id
    return -1


@epf_router.on(EpfAction.GET_COM_MESSAGES)
async def get_com_messages(
    packet: DecodedPacket,
    session: Session,
    engine: WorldEngine,
) -> None:
    """``f#epfgm`` — spy-phone COM bulletin list + unread flag."""
    player = session.player
    if player is None or engine.epf is None:
        return
    has_unread, rows = await engine.epf.list_com_messages(player.penguin_id)
    await session.write(
        GetEpfMessagesPacket(
            has_unread=int(has_unread),
            messages=tuple(row.wire_token() for row in rows),
            room_id=_room_id(session, packet),
        )
    )


__all__ = ["get_com_messages"]
