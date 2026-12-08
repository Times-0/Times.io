"""Igloo interaction handlers (`p#pip` / `pir` / `ip` / `ir` / `if`)."""

from __future__ import annotations

from timesio.domain.puffle import apply_care
from timesio.domain.session import Session
from timesio.domain.world import WorldEngine
from timesio.enums import CoinLedgerReason, PuffleAction, PuffleCareKind
from timesio.errors import InsufficientFundsError, WireError
from timesio.protocol.adapters.puffle import care_puffle_string
from timesio.protocol.codec import DecodedPacket
from timesio.protocol.handlers.puffle import MovePuffleBody
from timesio.protocol.handlers.puffle.router import puffle_router
from timesio.protocol.packets import (
    InitInteractionPlayPacket,
    InitInteractionRestPacket,
    InteractionFeedPacket,
    InteractionPlayPacket,
    InteractionRestPacket,
    WireEncodable,
)


def _room_id(session: Session, packet: DecodedPacket, room_internal: int | None) -> int:
    if packet.room_id is not None:
        return packet.room_id
    if room_internal is not None:
        return room_internal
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


@puffle_router.on(PuffleAction.INIT_INTERACTION_PLAY)
async def init_interaction_play(
    body: MovePuffleBody,
    packet: DecodedPacket,
    session: Session,
    engine: WorldEngine,
) -> None:
    player = session.player
    if player is None or engine.puffles is None:
        return
    if await engine.puffles.get_owned(player.penguin_id, body.puffle_id) is None:
        return
    room = engine.rooms.room_of(player.penguin_id)
    await _broadcast(
        engine,
        session,
        InitInteractionPlayPacket(
            room_id=_room_id(session, packet, room.internal_id if room else None),
            puffle_id=body.puffle_id,
            x=body.x,
            y=body.y,
        ),
    )


@puffle_router.on(PuffleAction.INIT_INTERACTION_REST)
async def init_interaction_rest(
    body: MovePuffleBody,
    packet: DecodedPacket,
    session: Session,
    engine: WorldEngine,
) -> None:
    player = session.player
    if player is None or engine.puffles is None:
        return
    if await engine.puffles.get_owned(player.penguin_id, body.puffle_id) is None:
        return
    room = engine.rooms.room_of(player.penguin_id)
    await _broadcast(
        engine,
        session,
        InitInteractionRestPacket(
            room_id=_room_id(session, packet, room.internal_id if room else None),
            puffle_id=body.puffle_id,
            x=body.x,
            y=body.y,
        ),
    )


@puffle_router.on(PuffleAction.INTERACTION_PLAY)
async def interaction_play(
    body: MovePuffleBody,
    packet: DecodedPacket,
    session: Session,
    engine: WorldEngine,
) -> None:
    player = session.player
    if player is None or engine.puffles is None:
        return
    outcome = await engine.puffles.apply_care(
        player.penguin_id, body.puffle_id, PuffleCareKind.PLAY
    )
    if outcome is None:
        return
    room = engine.rooms.room_of(player.penguin_id)
    await _broadcast(
        engine,
        session,
        InteractionPlayPacket(
            puffle=care_puffle_string(outcome.puffle),
            x=body.x,
            y=body.y,
            room_id=_room_id(session, packet, room.internal_id if room else None),
        ),
    )


@puffle_router.on(PuffleAction.INTERACTION_REST)
async def interaction_rest(
    body: MovePuffleBody,
    packet: DecodedPacket,
    session: Session,
    engine: WorldEngine,
) -> None:
    player = session.player
    if player is None or engine.puffles is None:
        return
    outcome = await engine.puffles.apply_care(
        player.penguin_id, body.puffle_id, PuffleCareKind.REST
    )
    if outcome is None:
        return
    room = engine.rooms.room_of(player.penguin_id)
    await _broadcast(
        engine,
        session,
        InteractionRestPacket(
            puffle=care_puffle_string(outcome.puffle),
            x=body.x,
            y=body.y,
            room_id=_room_id(session, packet, room.internal_id if room else None),
        ),
    )


@puffle_router.on(PuffleAction.INTERACTION_FEED)
async def interaction_feed(
    body: MovePuffleBody,
    packet: DecodedPacket,
    session: Session,
    engine: WorldEngine,
) -> None:
    player = session.player
    if player is None or engine.puffles is None:
        return
    owned = await engine.puffles.get_owned(player.penguin_id, body.puffle_id)
    if owned is None:
        return

    _meters, cost, _play = apply_care(owned.care, PuffleCareKind.FEED)
    coins = 0
    if cost > 0 and engine.economy is not None:
        try:
            entry = await engine.economy.debit(
                player.penguin_id,
                cost,
                reason=CoinLedgerReason.PUFFLE_CARE,
                push=False,
            )
        except InsufficientFundsError:
            await session.write(WireError.INSUFFICIENT_FUNDS.as_packet())
            return
        coins = entry.balance_after
    outcome = await engine.puffles.apply_care(
        player.penguin_id, body.puffle_id, PuffleCareKind.FEED
    )
    if outcome is None:
        return
    room = engine.rooms.room_of(player.penguin_id)
    await _broadcast(
        engine,
        session,
        InteractionFeedPacket(
            coins=coins,
            puffle=care_puffle_string(outcome.puffle),
            x=body.x,
            y=body.y,
            room_id=_room_id(session, packet, room.internal_id if room else None),
        ),
    )


__all__ = [
    "init_interaction_play",
    "init_interaction_rest",
    "interaction_feed",
    "interaction_play",
    "interaction_rest",
]
