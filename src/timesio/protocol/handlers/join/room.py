"""``j#jr`` join-room handler."""

from __future__ import annotations

from timesio.domain.session import Session
from timesio.domain.world import WorldEngine
from timesio.enums import JoinAction
from timesio.errors import WireError
from timesio.protocol.codec import DecodedPacket
from timesio.protocol.handlers.join import JoinRoomBody
from timesio.protocol.handlers.join.router import join_router
from timesio.protocol.handlers.toy.sync import sync_open_toys


@join_router.on(JoinAction.JOIN_ROOM)
async def join_room(
    body: JoinRoomBody,
    packet: DecodedPacket,
    session: Session,
    engine: WorldEngine,
) -> None:
    del packet
    if session.player is None:
        await session.write(WireError.LOGIN_FAIL.as_packet())
        return
    # Leave table seat before room transfer (MIT Houdini room-join table cleanup).
    if engine.tables is not None:
        await engine.tables.leave_table(session)
    # Drop solo arcade session before transfer so ``playing`` does not BUSY the join.
    if engine.games is not None and session.player is not None:
        game = engine.games.session_of(session.player.penguin_id)
        if game is not None and body.ext_id != game.definition.room_ext_id:
            await engine.games.leave(session, restore_room=False)
    result = await engine.rooms.join(session, body.ext_id, x=body.x, y=body.y)
    if isinstance(result, WireError):
        await session.write(engine.rooms.error_message(result))
        return
    if engine.games is not None:
        await engine.games.on_room_leave(session)
    # Card-Jitsu Snow: Timeline emits ``mpsk`` on enter game room ``996``.
    if engine.card_jitsu_snow is not None:
        await engine.card_jitsu_snow.on_join_snow_game(
            session,
            room_ext_id=result.room.ext_id,
            room_internal_id=result.room.internal_id,
        )
    await sync_open_toys(session, engine)


__all__ = ["join_room"]
