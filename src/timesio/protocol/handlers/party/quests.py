"""Party quest handlers (`party#qtaskcomplete` / ``qtupdate``)."""

from __future__ import annotations

from timesio.domain.party import PartyError
from timesio.domain.session import Session
from timesio.domain.world import WorldEngine
from timesio.enums import PartyAction
from timesio.protocol.codec import DecodedPacket
from timesio.protocol.handlers.party import QuestTaskCompleteBody, QuestTaskUpdateBody
from timesio.protocol.handlers.party.router import party_router


@party_router.on(PartyAction.QUEST_TASK_COMPLETE)
async def complete_quest_task(
    body: QuestTaskCompleteBody,
    packet: DecodedPacket,
    session: Session,
    engine: WorldEngine,
) -> None:
    """``party#qtaskcomplete`` — mark a quest task bit complete."""
    del packet
    if session.player is None or engine.party is None:
        return
    await engine.party.complete_quest_task(session, body.task_index)


@party_router.on(PartyAction.QUEST_TASK_UPDATE)
async def quest_task_update(
    body: QuestTaskUpdateBody,
    packet: DecodedPacket,
    session: Session,
    engine: WorldEngine,
) -> None:
    """``party#qtupdate`` — capped quest coin grant + balance reply."""
    del packet
    if session.player is None or engine.party is None:
        return
    result = await engine.party.quest_update(session, body.coins)
    if isinstance(result, PartyError) and result.wire is not None:
        await session.write(result.wire.as_packet())


__all__ = [
    "complete_quest_task",
    "quest_task_update",
]
