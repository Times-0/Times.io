"""``j#jp`` join-player / igloo handler."""

from __future__ import annotations

from timesio.domain.session import Session
from timesio.domain.world import WorldEngine
from timesio.enums import JoinAction
from timesio.errors import WireError
from timesio.protocol.adapters.igloo import decode_join_player_args
from timesio.protocol.codec import DecodedPacket
from timesio.protocol.handlers.join import JoinPlayerBody
from timesio.protocol.handlers.join.router import join_router
from timesio.protocol.handlers.toy.sync import sync_open_toys


@join_router.on(JoinAction.JOIN_PLAYER)
async def join_player(
    body: JoinPlayerBody,
    packet: DecodedPacket,
    session: Session,
    engine: WorldEngine,
) -> None:
    del packet
    player = session.player
    if player is None:
        await session.write(WireError.LOGIN_FAIL.as_packet())
        return
    if engine.igloos is None:
        return
    if engine.tables is not None:
        await engine.tables.leave_table(session)

    owner_id, place_type = decode_join_player_args(
        body.player_ref,
        body.place_type,
        capability=player.capability,
    )
    if owner_id <= 0:
        return

    result = await engine.igloos.join_player(
        session,
        owner_id,
        place_type,
        nickname=player.nickname if owner_id == player.penguin_id else None,
    )
    if result is None:
        # Closed / backyard gate: silent stay (behavior inventory).
        return
    if isinstance(result, WireError):
        await session.write(engine.rooms.error_message(result))
        return
    if engine.presence is not None and session.player is not None:
        await engine.presence.set_place(
            session.player.penguin_id,
            str(result.room.ext_id),
        )
    await sync_open_toys(session, engine)


__all__ = ["join_player"]
