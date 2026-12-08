"""EPF medal shop handler (`f#epfai`)."""

from __future__ import annotations

from timesio.domain.epf import EpfError
from timesio.domain.session import Session
from timesio.domain.world import WorldEngine
from timesio.enums import EpfAction
from timesio.protocol.codec import DecodedPacket
from timesio.protocol.handlers.epf import AddEpfItemBody
from timesio.protocol.handlers.epf.router import epf_router
from timesio.protocol.packets import AddEpfItemPacket


def _room_id(session: Session, packet: DecodedPacket) -> int:
    if packet.room_id is not None:
        return packet.room_id
    if session.player is not None and session.player.room_id is not None:
        return session.player.room_id
    return -1


@epf_router.on(EpfAction.ADD_EPF_ITEM)
async def add_epf_item(
    body: AddEpfItemBody,
    packet: DecodedPacket,
    session: Session,
    engine: WorldEngine,
) -> None:
    """``f#epfai`` — buy an EPF catalog item with agent medals."""
    player = session.player
    if player is None or engine.epf is None:
        return
    try:
        result = await engine.epf.buy_item(player.penguin_id, body.item_id)
    except EpfError as exc:
        if exc.wire is not None:
            await session.write(exc.wire.as_packet(room_id=_room_id(session, packet)))
        return
    player.inventory.add(result.item_id)
    await session.write(
        AddEpfItemPacket(
            agent_medals=result.agent_medals,
            room_id=_room_id(session, packet),
        )
    )


__all__ = ["add_epf_item"]
