"""Follow-path handler (`u#followpath`)."""

from __future__ import annotations

from timesio.domain.session import Session
from timesio.domain.world import WorldEngine
from timesio.enums import ConnectionPhase, UserAction
from timesio.protocol.codec import DecodedPacket
from timesio.protocol.handlers.user import FollowPathBody
from timesio.protocol.handlers.user.router import user_router


@user_router.on(UserAction.FOLLOW_PATH, phases=(ConnectionPhase.WORLD,))
async def follow_path(
    body: FollowPathBody,
    packet: DecodedPacket,
    session: Session,
    engine: WorldEngine,
) -> None:
    """``u#followpath`` — room broadcast ``followpath`` (path id)."""
    del packet
    await engine.rooms.follow_path(session, body.path_id)


__all__ = ["follow_path"]
