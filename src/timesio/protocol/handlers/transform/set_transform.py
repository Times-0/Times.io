"""Set player transformation handler (`pt#spts`)."""

from __future__ import annotations

from timesio.domain.session import Session
from timesio.domain.transform import TransformError
from timesio.domain.world import WorldEngine
from timesio.enums import TransformAction
from timesio.protocol.codec import DecodedPacket
from timesio.protocol.handlers.transform import SetPlayerTransformationBody
from timesio.protocol.handlers.transform.router import transform_router
from timesio.protocol.packets import SetPlayerTransformationPacket


def _room_id(session: Session, packet: DecodedPacket) -> int:
    if packet.room_id is not None:
        return packet.room_id
    if session.player is not None and session.player.room_id is not None:
        return session.player.room_id
    return -1


@transform_router.on(TransformAction.SET_PLAYER_TRANSFORMATION)
async def set_player_transformation(
    body: SetPlayerTransformationBody,
    packet: DecodedPacket,
    session: Session,
    engine: WorldEngine,
) -> None:
    """``pt#spts`` — set avatar sprite and broadcast ``spts`` to the room."""
    player = session.player
    if player is None or engine.transform is None:
        return

    result = await engine.transform.set_transform(player, body.avatar_id)
    if isinstance(result, TransformError):
        if result.wire is not None:
            await session.write(result.wire.as_packet(room_id=_room_id(session, packet)))
        return

    room = (
        None
        if player.room_id is None
        else engine.rooms.get_by_internal(player.room_id)
    )
    outbound = SetPlayerTransformationPacket(
        penguin_id=result.penguin_id,
        avatar_id=result.avatar_id,
        room_id=room.internal_id if room is not None else _room_id(session, packet),
    )
    if room is None:
        await session.write(outbound)
        return
    await engine.rooms.broadcast(room, outbound)


__all__ = ["set_player_transformation"]
