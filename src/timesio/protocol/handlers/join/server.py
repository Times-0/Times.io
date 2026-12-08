"""Join-server handlers (`j#js`) — confirm bind + world attach."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict

from timesio.auth.player_load import PlayerLoader
from timesio.domain.presence import PresenceService
from timesio.domain.session import Session
from timesio.domain.world import WorldEngine
from timesio.enums import AuthFailureKind, JoinAction
from timesio.errors import AuthError
from timesio.protocol.codec import DecodedPacket
from timesio.protocol.handlers.join.router import join_router


class JoinServerBody(BaseModel):
    """``j#js`` args: penguin id + confirm token."""

    model_config = ConfigDict(frozen=True)

    penguin_id: int = 1
    confirm_token: str = ""


@join_router.on(JoinAction.JOIN_SERVER)
async def join_server(
    body: JoinServerBody,
    packet: DecodedPacket,
    session: Session,
    engine: WorldEngine,
    player_loader: PlayerLoader | None = None,
    presence: PresenceService | None = None,
) -> None:
    del packet  # available for raw-arg escape; spine uses typed body
    if session.player is None:
        try:
            bound = await _bind_player_from_confirm(
                body,
                session=session,
                engine=engine,
                player_loader=player_loader,
                presence=presence,
            )
        except AuthError as exc:
            await session.write(exc.wire.as_packet())
            return
        if not bound:
            return
    await engine.join_server(session)


async def _bind_player_from_confirm(
    body: JoinServerBody,
    *,
    session: Session,
    engine: WorldEngine,
    player_loader: PlayerLoader | None,
    presence: PresenceService | None,
) -> bool:
    """Consume confirm + load profile; return False if attach already wrote an error."""
    if not body.confirm_token:
        raise AuthError(AuthFailureKind.CONFIRM_INVALID)
    if presence is None or player_loader is None:
        raise AuthError(AuthFailureKind.CONFIRM_INVALID)

    capability = await presence.consume_confirm(body.penguin_id, body.confirm_token)
    if capability is None:
        raise AuthError(AuthFailureKind.CONFIRM_INVALID)

    player = await player_loader.load_runtime(body.penguin_id, capability=capability)
    if player is None:
        raise AuthError(AuthFailureKind.PROFILE_MISSING)

    active_ban = await player_loader.active_ban(body.penguin_id)
    err = await engine.attach_session(session, player, active_ban=active_ban)
    if err is not None:
        await session.write(err)
        return False
    return True


__all__ = [
    "JoinServerBody",
    "join_server",
]
