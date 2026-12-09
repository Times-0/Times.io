"""Shared solo mini-game session handlers (`j#jg` / `z#zo` / `z#lz`)."""

from __future__ import annotations

from timesio.domain.session import Session
from timesio.domain.world import WorldEngine
from timesio.enums import JoinAction, MatchRulesKey, WaddleAction
from timesio.errors import MatchError
from timesio.protocol.codec import DecodedPacket
from timesio.protocol.handlers.game import GameOverBody
from timesio.protocol.handlers.join import JoinArcadeGameBody
from timesio.protocol.handlers.join.router import join_router
from timesio.protocol.handlers.waddle.router import waddle_router


@join_router.on(JoinAction.JOIN_GAME)
async def join_arcade_game(
    body: JoinArcadeGameBody,
    packet: DecodedPacket,
    session: Session,
    engine: WorldEngine,
) -> None:
    del packet
    if engine.games is None:
        return
    # Leave table seat before arcade transfer (same cleanup as ``j#jr``).
    if engine.tables is not None:
        await engine.tables.leave_table(session)
    result = await engine.games.enter(session, body.room_ext_id)
    if isinstance(result, MatchError) and result.wire is not None:
        await session.write(result.wire.as_packet())


@waddle_router.on(WaddleAction.GAME_OVER)
async def game_over(
    body: GameOverBody,
    packet: DecodedPacket,
    session: Session,
    engine: WorldEngine,
) -> None:
    del packet
    player = session.player
    if player is None:
        return
    # Sled: inbound ``zo`` claims finish place (Timeline + Houdini payout path).
    if engine.matches is not None:
        match = engine.matches.match_of(player.penguin_id)
        if match is not None:
            if match.definition.rules_key == MatchRulesKey.SLED.value:
                sled = await engine.matches.claim_finish(session)
                if isinstance(sled, MatchError) and sled.wire is not None:
                    await session.write(sled.wire.as_packet())
            # Other multiplayer waddles ignore inbound ``zo``.
            return
    if player.table_id is not None:
        return
    if engine.games is None:
        return
    result = await engine.games.score(session, body.score)
    if isinstance(result, MatchError) and result.wire is not None:
        await session.write(result.wire.as_packet())


@waddle_router.on(WaddleAction.LEAVE_GAME)
async def leave_arcade_game(
    packet: DecodedPacket,
    session: Session,
    engine: WorldEngine,
) -> None:
    del packet
    if engine.games is None:
        return
    await engine.games.leave(session, restore_room=True)


__all__ = [
    "game_over",
    "join_arcade_game",
    "leave_arcade_game",
]
