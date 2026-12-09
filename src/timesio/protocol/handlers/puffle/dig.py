"""Puffle dig handlers (`p#puffledig` / `puffledigoncommand` / `getdigcooldown`)."""

from __future__ import annotations

from timesio.domain.session import Session
from timesio.domain.world import WorldEngine
from timesio.enums import CoinLedgerReason, DigTreasureKind, PuffleAction
from timesio.protocol.codec import DecodedPacket
from timesio.protocol.handlers.puffle.router import puffle_router
from timesio.protocol.packets import (
    GetDigCooldownPacket,
    GoldNuggetCurrenciesPacket,
    NoDigPacket,
    PuffleDigPacket,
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


async def _run_dig(
    *,
    packet: DecodedPacket,
    session: Session,
    engine: WorldEngine,
    on_command: bool,
) -> None:
    player = session.player
    if player is None or engine.puffles is None:
        return
    if player.walking_puffle_id <= 0:
        return

    outcome = await engine.puffles.dig(player.penguin_id, on_command=on_command)
    if outcome is None:
        return

    room_id = _room_id(session, packet)
    if outcome.nodig:
        await _broadcast(
            engine,
            session,
            NoDigPacket(penguin_id=player.penguin_id, room_id=room_id),
        )
        return

    assert outcome.treasure is not None
    if (
        outcome.treasure is DigTreasureKind.COINS
        and outcome.quantity > 0
        and engine.economy is not None
    ):
        await engine.economy.credit(
            player.penguin_id,
            outcome.quantity,
            reason=CoinLedgerReason.PUFFLE_DIG,
            push=False,
        )

    await _broadcast(
        engine,
        session,
        PuffleDigPacket(
            penguin_id=player.penguin_id,
            puffle_id=outcome.puffle_id,
            treasure_type=outcome.treasure.wire_id,
            item_id=outcome.item_id,
            quantity=outcome.quantity,
            first_dig=int(outcome.first_dig),
            room_id=room_id,
        ),
    )

    if outcome.treasure is DigTreasureKind.GOLDEN:
        await session.write(
            GoldNuggetCurrenciesPacket(nuggets=outcome.nuggets, room_id=room_id)
        )


@puffle_router.on(PuffleAction.GET_DIG_COOLDOWN)
async def get_dig_cooldown(
    packet: DecodedPacket,
    session: Session,
    engine: WorldEngine,
) -> None:
    player = session.player
    if player is None or engine.puffles is None:
        return
    remaining = engine.puffles.dig_cooldown_remaining(player.penguin_id)
    await session.write(
        GetDigCooldownPacket(
            seconds=remaining,
            room_id=_room_id(session, packet),
        )
    )


@puffle_router.on(PuffleAction.PUFFLE_DIG)
async def puffle_dig(
    packet: DecodedPacket,
    session: Session,
    engine: WorldEngine,
) -> None:
    await _run_dig(packet=packet, session=session, engine=engine, on_command=False)


@puffle_router.on(PuffleAction.PUFFLE_DIG_ON_COMMAND)
async def puffle_dig_on_command(
    packet: DecodedPacket,
    session: Session,
    engine: WorldEngine,
) -> None:
    await _run_dig(packet=packet, session=session, engine=engine, on_command=True)


__all__ = ["get_dig_cooldown", "puffle_dig", "puffle_dig_on_command"]
