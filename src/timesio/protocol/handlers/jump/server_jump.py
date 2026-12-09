"""Server-jump confirm handler (`q#sj`)."""

from __future__ import annotations

import secrets

from timesio.domain.presence import PresenceService
from timesio.domain.session import Session
from timesio.domain.world import WorldEngine
from timesio.enums import JumpAction, JumpLineMode
from timesio.protocol.codec import DecodedPacket
from timesio.protocol.handlers.jump import ServerJumpBody
from timesio.protocol.handlers.jump.router import jump_router
from timesio.protocol.packets import ServerJumpLeavingPacket, ServerJumpPacket


def _room_id(session: Session, packet: DecodedPacket) -> int:
    if packet.room_id is not None:
        return packet.room_id
    if session.player is not None and session.player.room_id is not None:
        return session.player.room_id
    return -1


@jump_router.on(JumpAction.SERVER_JUMP)
async def server_jump(
    body: ServerJumpBody,
    packet: DecodedPacket,
    session: Session,
    engine: WorldEngine,
    presence: PresenceService | None = None,
) -> None:
    """``q#sj`` — mint Redis confirm for cross-world / JumpLine handoff.

    Reuses :meth:`PresenceService.mint_confirm` (same ``conf:{id}`` bridge as
    login). Room peers get ``sjf``; the jumper receives ``sj`` with the bare
    confirm token for a later ``j#js`` consume on the destination world.
    """
    player = session.player
    if player is None:
        return
    presence_svc = presence if presence is not None else engine.presence
    if presence_svc is None:
        return

    player.jumping = True
    room_id = _room_id(session, packet)
    room = None if player.room_id is None else engine.rooms.get_by_internal(player.room_id)
    leaving = ServerJumpLeavingPacket(penguin_id=player.penguin_id, room_id=room_id)
    if room is not None:
        await engine.rooms.broadcast(room, leaving)
    else:
        await session.write(leaving)

    token = secrets.token_urlsafe(24)
    await presence_svc.mint_confirm(
        player.penguin_id,
        token,
        capability=player.capability,
    )
    await session.write(
        ServerJumpPacket(
            jumpline=1 if body.mode == JumpLineMode.JUMP_LINE else 0,
            confirm_token=token,
            room_id=room_id,
        )
    )


__all__ = ["server_jump"]
