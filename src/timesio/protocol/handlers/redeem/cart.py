"""Treasure-book / catalog cart handler (`red#rscrt`)."""

from __future__ import annotations

from timesio.domain.redeem import RedeemError
from timesio.domain.session import Session
from timesio.domain.world import WorldEngine
from timesio.enums import RedeemAction
from timesio.protocol.codec import DecodedPacket
from timesio.protocol.handlers.redeem import RedeemCatalogCartBody
from timesio.protocol.handlers.redeem.router import redeem_router
from timesio.protocol.packets import RedeemCatalogCartPacket


def _room_id(session: Session, packet: DecodedPacket) -> int:
    if packet.room_id is not None:
        return packet.room_id
    if session.player is not None and session.player.room_id is not None:
        return session.player.room_id
    return -1


@redeem_router.on(RedeemAction.REDEEM_CATALOG_CART)
async def redeem_catalog_cart(
    body: RedeemCatalogCartBody,
    packet: DecodedPacket,
    session: Session,
    engine: WorldEngine,
) -> None:
    """``red#rscrt`` — apply treasure-book cart choices for a pending CATALOG code."""
    player = session.player
    if player is None or engine.redeem is None:
        return
    room = _room_id(session, packet)
    choices = [part for part in body.choices.split(",") if part]
    try:
        result = await engine.redeem.redeem_catalog_cart(
            player.penguin_id,
            body.code,
            choices,
        )
    except RedeemError as exc:
        await session.write(exc.wire.as_packet(room_id=room))
        return

    for item_id in result.item_ids:
        player.inventory.add(item_id)
    coins: int | str = result.coins if result.coins else ""
    await session.write(
        RedeemCatalogCartPacket(
            awards=",".join(str(i) for i in result.item_ids),
            coins=coins,
            room_id=room,
        )
    )


__all__ = ["redeem_catalog_cart"]
