"""Puffle name-check handlers (`p#checkpufflename` / `p#pcn`)."""

from __future__ import annotations

from timesio.domain.puffle import check_puffle_name
from timesio.domain.session import Session
from timesio.enums import PuffleAction
from timesio.protocol.codec import DecodedPacket
from timesio.protocol.handlers.puffle import CheckPuffleNameBody
from timesio.protocol.handlers.puffle.router import puffle_router
from timesio.protocol.packets import CheckPuffleNamePacket, CheckPuffleNameShortPacket


def _room_id(session: Session, packet: DecodedPacket) -> int:
    if packet.room_id is not None:
        return packet.room_id
    if session.player is not None and session.player.room_id is not None:
        return session.player.room_id
    return -1


@puffle_router.on(PuffleAction.CHECK_PUFFLE_NAME)
async def check_puffle_name_full(
    body: CheckPuffleNameBody,
    packet: DecodedPacket,
    session: Session,
) -> None:
    ok = int(check_puffle_name(body.name))
    await session.write(
        CheckPuffleNamePacket(
            name=body.name.strip(),
            ok=ok,
            room_id=_room_id(session, packet),
        )
    )


@puffle_router.on(PuffleAction.CHECK_PUFFLE_NAME_SHORT)
async def check_puffle_name_short(
    body: CheckPuffleNameBody,
    packet: DecodedPacket,
    session: Session,
) -> None:
    ok = int(check_puffle_name(body.name))
    await session.write(
        CheckPuffleNameShortPacket(
            name=body.name.strip(),
            ok=ok,
            room_id=_room_id(session, packet),
        )
    )


__all__ = ["check_puffle_name_full", "check_puffle_name_short"]
