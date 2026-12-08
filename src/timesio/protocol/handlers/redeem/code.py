"""Redeem promotional / catalog code handler (`red#rsc`)."""

from __future__ import annotations

from timesio.domain.redeem import (
    CATALOG_WIRE_TYPE,
    CatalogPreviewResult,
    RedeemError,
    StandardRedeemResult,
)
from timesio.domain.session import Session
from timesio.domain.world import WorldEngine
from timesio.enums import RedeemAction
from timesio.protocol.codec import DecodedPacket
from timesio.protocol.handlers.redeem import RedeemCodeBody
from timesio.protocol.handlers.redeem.router import redeem_router
from timesio.protocol.packets import RedeemCatalogPreviewPacket, RedeemCodePacket


def _room_id(session: Session, packet: DecodedPacket) -> int:
    if packet.room_id is not None:
        return packet.room_id
    if session.player is not None and session.player.room_id is not None:
        return session.player.room_id
    return -1


@redeem_router.on(RedeemAction.REDEEM_CODE)
async def redeem_code(
    body: RedeemCodeBody,
    packet: DecodedPacket,
    session: Session,
    engine: WorldEngine,
) -> None:
    """``red#rsc`` — validate code; grant standard awards or open catalog preview."""
    player = session.player
    if player is None or engine.redeem is None:
        return
    room = _room_id(session, packet)
    try:
        result = await engine.redeem.redeem_code(
            player.penguin_id,
            body.code,
            owned_item_ids=player.inventory,
        )
    except RedeemError as exc:
        await session.write(exc.wire.as_packet(room_id=room))
        return

    if isinstance(result, CatalogPreviewResult):
        for token in result.award_tokens:
            # ``item123,1`` → sync hot inventory when newly allowed.
            if token.startswith("item") and token.endswith(",1"):
                item_part = token[4:].split(",", 1)[0]
                if item_part.isdigit():
                    player.inventory.add(int(item_part))
        await session.write(
            RedeemCatalogPreviewPacket(
                unlock_count=result.unlock_count,
                owned_ids=",".join(str(i) for i in result.owned_item_ids),
                catalog_redeem_count=result.catalog_redeem_count,
                has_awards=1 if result.award_tokens else 0,
                awards="|".join(result.award_tokens),
                room_id=room,
                wire_type=CATALOG_WIRE_TYPE,
            )
        )
        return

    assert isinstance(result, StandardRedeemResult)
    for item_id in result.item_ids:
        player.inventory.add(item_id)
    coins: int | str = result.coins if result.coins else ""
    await session.write(
        RedeemCodePacket(
            code_type=result.code_type.value,
            awards=",".join(str(i) for i in result.item_ids),
            coins=coins,
            room_id=room,
        )
    )


__all__ = ["redeem_code"]
