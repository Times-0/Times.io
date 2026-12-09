"""Gold puffle reveal (`p#revealgoldpuffle`)."""

from __future__ import annotations

from timesio.domain.session import Session
from timesio.domain.world import WorldEngine
from timesio.enums import PuffleAction
from timesio.protocol.codec import DecodedPacket
from timesio.protocol.handlers.puffle.router import puffle_router
from timesio.protocol.packets import RevealGoldPufflePacket, WireEncodable


def _room_id(session: Session, packet: DecodedPacket) -> int:
    if packet.room_id is not None:
        return packet.room_id
    if session.player is not None and session.player.room_id is not None:
        return session.player.room_id
    return -1


async def _broadcast(
    engine: WorldEngine,
    session: Session,
    packet: WireEncodable,
) -> None:
    player = session.player
    if player is None:
        await session.write(packet)
        return
    room = engine.rooms.room_of(player.penguin_id)
    if room is None:
        await session.write(packet)
        return
    await engine.rooms.broadcast(room, packet)


@puffle_router.on(PuffleAction.REVEAL_GOLD_PUFFLE)
async def reveal_gold_puffle(
    packet: DecodedPacket,
    session: Session,
    engine: WorldEngine,
) -> None:
    player = session.player
    if player is None or engine.puffles is None:
        return
    if not engine.puffles.can_reveal_gold_puffle(player.penguin_id):
        return
    await _broadcast(
        engine,
        session,
        RevealGoldPufflePacket(
            penguin_id=player.penguin_id,
            room_id=_room_id(session, packet),
        ),
    )


__all__ = ["reveal_gold_puffle"]
