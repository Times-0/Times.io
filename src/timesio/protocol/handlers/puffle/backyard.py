"""Backyard swap / walk-swap / return / hat (`puffleswap` / `pufflewalkswap` / `prp` / `puphi`)."""

from __future__ import annotations

from timesio.domain.puffle import PuffleCareError
from timesio.domain.session import Session
from timesio.domain.world import WorldEngine
from timesio.enums import IglooPlaceType, PuffleAction
from timesio.errors import WireError
from timesio.protocol.adapters.puffle import walk_ack_string
from timesio.protocol.codec import DecodedPacket
from timesio.protocol.handlers.puffle import (
    PuffleIdBody,
    PuffleSwapBody,
    UpdatePuffleHatBody,
)
from timesio.protocol.handlers.puffle.router import puffle_router
from timesio.protocol.packets import (
    PuffleSwapPacket,
    PuffleWalkSwapPacket,
    ReturnPufflePacket,
    UpdatePuffleHatPacket,
    WalkPufflePacket,
    WireEncodable,
)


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


def _park_previous_in_backyard(engine: WorldEngine, session: Session) -> bool:
    player = session.player
    if player is None:
        return False
    room = engine.rooms.room_of(player.penguin_id)
    if room is None:
        return True
    # Park into backyard unless the owner is currently inside their igloo shell.
    return room.igloo_place_type is not IglooPlaceType.IGLOO


@puffle_router.on(PuffleAction.PUFFLE_SWAP)
async def puffle_swap(
    body: PuffleSwapBody,
    packet: DecodedPacket,
    session: Session,
    engine: WorldEngine,
) -> None:
    player = session.player
    if player is None or engine.puffles is None:
        return
    place = body.place.strip().lower()
    if place not in {"igloo", "backyard"}:
        return
    try:
        updated = await engine.puffles.swap_place(
            player.penguin_id,
            body.puffle_id,
            backyard=place == "backyard",
        )
    except PuffleCareError as exc:
        wire = exc.wire or WireError.MAX_IGLOO_PUFFLES
        await session.write(wire.as_packet(room_id=_room_id(session, packet)))
        return
    if updated is None:
        return
    await _broadcast(
        engine,
        session,
        PuffleSwapPacket(
            puffle_id=updated.puffle_id,
            place=place,
            room_id=_room_id(session, packet),
        ),
    )


@puffle_router.on(PuffleAction.PUFFLE_WALK_SWAP)
async def puffle_walk_swap(
    body: PuffleIdBody,
    packet: DecodedPacket,
    session: Session,
    engine: WorldEngine,
) -> None:
    player = session.player
    if player is None or engine.puffles is None:
        return
    result = await engine.puffles.walk_swap(
        player,
        body.puffle_id,
        park_previous_in_backyard=_park_previous_in_backyard(engine, session),
    )
    if result is None:
        return
    await _broadcast(
        engine,
        session,
        PuffleWalkSwapPacket(
            penguin_id=player.penguin_id,
            puffle_id=result.puffle_id,
            puffle_type_id=result.puffle_type_id,
            walked=1,
            hat=result.hat,
            room_id=_room_id(session, packet),
        ),
    )


@puffle_router.on(PuffleAction.RETURN_PUFFLE)
async def return_puffle(
    body: PuffleIdBody,
    packet: DecodedPacket,
    session: Session,
    engine: WorldEngine,
) -> None:
    player = session.player
    if player is None or engine.puffles is None:
        return
    ok = await engine.puffles.return_puffle(player, body.puffle_id)
    if not ok:
        return
    await _broadcast(
        engine,
        session,
        ReturnPufflePacket(
            puffle_id=body.puffle_id,
            room_id=_room_id(session, packet),
        ),
    )


@puffle_router.on(PuffleAction.UPDATE_PUFFLE_HAT)
async def update_puffle_hat(
    body: UpdatePuffleHatBody,
    packet: DecodedPacket,
    session: Session,
    engine: WorldEngine,
) -> None:
    player = session.player
    if player is None or engine.puffles is None:
        return
    updated = await engine.puffles.set_hat(
        player.penguin_id,
        body.puffle_id,
        body.hat_id,
    )
    if updated is None:
        return
    room_id = _room_id(session, packet)
    await _broadcast(
        engine,
        session,
        UpdatePuffleHatPacket(
            puffle_id=updated.puffle_id,
            hat_id=updated.hat,
            room_id=room_id,
        ),
    )
    if updated.walked:
        await _broadcast(
            engine,
            session,
            WalkPufflePacket(
                room_id=room_id,
                penguin_id=player.penguin_id,
                puffle=walk_ack_string(updated.puffle_id, walked=True),
            ),
        )


__all__ = [
    "puffle_swap",
    "puffle_walk_swap",
    "return_puffle",
    "update_puffle_hat",
]
