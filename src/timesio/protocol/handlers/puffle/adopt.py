"""``p#pn`` adopt handler."""

from __future__ import annotations

from timesio.domain.puffle import ADOPT_COST
from timesio.domain.session import Session
from timesio.domain.world import WorldEngine
from timesio.enums import CoinLedgerReason, PuffleAction
from timesio.errors import InsufficientFundsError, WireError
from timesio.protocol.adapters.puffle import care_puffle_string
from timesio.protocol.codec import DecodedPacket
from timesio.protocol.handlers.puffle import AdoptPuffleBody
from timesio.protocol.handlers.puffle.router import puffle_router
from timesio.protocol.packets import AdoptPufflePacket


@puffle_router.on(PuffleAction.ADOPT)
async def adopt_puffle(
    body: AdoptPuffleBody,
    packet: DecodedPacket,
    session: Session,
    engine: WorldEngine,
) -> None:
    player = session.player
    if player is None or engine.puffles is None:
        return

    coins = 0
    if engine.economy is not None:
        try:
            entry = await engine.economy.debit(
                player.penguin_id,
                ADOPT_COST,
                reason=CoinLedgerReason.PUFFLE_ADOPT,
                push=False,
            )
        except InsufficientFundsError:
            await session.write(WireError.INSUFFICIENT_FUNDS.as_packet())
            return
        coins = entry.balance_after

    try:
        adopted = await engine.puffles.adopt(
            player.penguin_id,
            puffle_type_id=body.puffle_type_id,
            name=body.name,
        )
    except ValueError:
        return

    room_id = packet.room_id if packet.room_id is not None else (
        player.room_id if player.room_id is not None else -1
    )
    await session.write(
        AdoptPufflePacket(
            coins=coins,
            puffle=care_puffle_string(adopted),
            room_id=room_id,
        )
    )


__all__ = ["adopt_puffle"]
