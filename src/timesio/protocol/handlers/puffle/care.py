"""Care handlers (`p#pf` / `pp` / `pr` / `pt` / `pb`)."""

from __future__ import annotations

from timesio.domain.puffle import CareOutcome, apply_care
from timesio.domain.session import Session
from timesio.domain.world import WorldEngine
from timesio.enums import CoinLedgerReason, PuffleAction, PuffleCareKind
from timesio.errors import InsufficientFundsError, WireError
from timesio.protocol.adapters.puffle import care_puffle_string
from timesio.protocol.codec import DecodedPacket
from timesio.protocol.handlers.puffle import PuffleIdBody, TreatPuffleBody
from timesio.protocol.handlers.puffle.router import puffle_router
from timesio.protocol.packets import (
    BathPufflePacket,
    FeedPufflePacket,
    PlayPufflePacket,
    RestPufflePacket,
    TreatPufflePacket,
    WireEncodable,
)


def _room_id(session: Session, packet: DecodedPacket) -> int:
    if packet.room_id is not None:
        return packet.room_id
    if session.player is not None and session.player.room_id is not None:
        return session.player.room_id
    return -1


async def _balance(engine: WorldEngine, penguin_id: int) -> int:
    if engine.economy is None:
        return 0
    return await engine.economy.balance(penguin_id)


async def _debit_care(
    engine: WorldEngine,
    session: Session,
    penguin_id: int,
    cost: int,
) -> int | None:
    """Debit care cost when economy is bound. Returns balance, or None on funds fail."""
    if cost <= 0:
        return await _balance(engine, penguin_id)
    if engine.economy is None:
        return 0
    try:
        entry = await engine.economy.debit(
            penguin_id,
            cost,
            reason=CoinLedgerReason.PUFFLE_CARE,
            push=False,
        )
    except InsufficientFundsError:
        await session.write(WireError.INSUFFICIENT_FUNDS.as_packet())
        return None
    return entry.balance_after


async def _broadcast_care(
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


async def _care(
    *,
    kind: PuffleCareKind,
    puffle_id: int,
    session: Session,
    engine: WorldEngine,
) -> tuple[CareOutcome, int] | None:
    player = session.player
    if player is None or engine.puffles is None:
        return None
    owned = await engine.puffles.get_owned(player.penguin_id, puffle_id)
    if owned is None:
        return None
    _meters, cost, _play_type = apply_care(owned.care, kind)
    coins = await _debit_care(engine, session, player.penguin_id, cost)
    if coins is None:
        return None
    outcome = await engine.puffles.apply_care(player.penguin_id, puffle_id, kind)
    if outcome is None:
        return None
    return outcome, coins


@puffle_router.on(PuffleAction.FEED)
async def feed_puffle(
    body: PuffleIdBody,
    packet: DecodedPacket,
    session: Session,
    engine: WorldEngine,
) -> None:
    result = await _care(
        kind=PuffleCareKind.FEED,
        puffle_id=body.puffle_id,
        session=session,
        engine=engine,
    )
    if result is None:
        return
    outcome, coins = result
    await _broadcast_care(
        engine,
        session,
        FeedPufflePacket(
            coins=coins,
            puffle=care_puffle_string(outcome.puffle),
            room_id=_room_id(session, packet),
        ),
    )


@puffle_router.on(PuffleAction.PLAY)
async def play_puffle(
    body: PuffleIdBody,
    packet: DecodedPacket,
    session: Session,
    engine: WorldEngine,
) -> None:
    result = await _care(
        kind=PuffleCareKind.PLAY,
        puffle_id=body.puffle_id,
        session=session,
        engine=engine,
    )
    if result is None:
        return
    outcome, _coins = result
    await _broadcast_care(
        engine,
        session,
        PlayPufflePacket(
            puffle=care_puffle_string(outcome.puffle),
            play_type=outcome.play_type,
            room_id=_room_id(session, packet),
        ),
    )


@puffle_router.on(PuffleAction.REST)
async def rest_puffle(
    body: PuffleIdBody,
    packet: DecodedPacket,
    session: Session,
    engine: WorldEngine,
) -> None:
    result = await _care(
        kind=PuffleCareKind.REST,
        puffle_id=body.puffle_id,
        session=session,
        engine=engine,
    )
    if result is None:
        return
    outcome, _coins = result
    await _broadcast_care(
        engine,
        session,
        RestPufflePacket(
            puffle=care_puffle_string(outcome.puffle),
            room_id=_room_id(session, packet),
        ),
    )


@puffle_router.on(PuffleAction.TREAT)
async def treat_puffle(
    body: TreatPuffleBody,
    packet: DecodedPacket,
    session: Session,
    engine: WorldEngine,
) -> None:
    result = await _care(
        kind=PuffleCareKind.TREAT,
        puffle_id=body.puffle_id,
        session=session,
        engine=engine,
    )
    if result is None:
        return
    outcome, coins = result
    await _broadcast_care(
        engine,
        session,
        TreatPufflePacket(
            coins=coins,
            puffle=care_puffle_string(outcome.puffle),
            treat_id=body.treat_id,
            room_id=_room_id(session, packet),
        ),
    )


@puffle_router.on(PuffleAction.BATH)
async def bath_puffle(
    body: PuffleIdBody,
    packet: DecodedPacket,
    session: Session,
    engine: WorldEngine,
) -> None:
    result = await _care(
        kind=PuffleCareKind.BATH,
        puffle_id=body.puffle_id,
        session=session,
        engine=engine,
    )
    if result is None:
        return
    outcome, coins = result
    await _broadcast_care(
        engine,
        session,
        BathPufflePacket(
            coins=coins,
            puffle=care_puffle_string(outcome.puffle),
            room_id=_room_id(session, packet),
        ),
    )


__all__ = [
    "bath_puffle",
    "feed_puffle",
    "play_puffle",
    "rest_puffle",
    "treat_puffle",
]
