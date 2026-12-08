"""Moderator ``o#k`` / ``o#m`` tools + handlers."""

from __future__ import annotations

import pytest

from timesio.domain.moderation_tools import ModerationToolsService, is_staff
from timesio.domain.player import PlayerRuntime
from timesio.domain.session import memory_session
from timesio.domain.world import WorldEngine
from timesio.enums import (
    ConnectionPhase,
    ModerationAction,
    ModerationToolAction,
    ModerationToolStatus,
    ModeratorLevel,
    XtCategory,
    xt_action_key,
)
from timesio.protocol.codec import decode_packet
from timesio.protocol.handlers import KickBody, MuteBody, build_world_router, moderation_router
from timesio.protocol.router import HandlerDeps, body_from_packet


def test_moderation_action_keys_and_bodies() -> None:
    assert xt_action_key(XtCategory.MODERATION, ModerationToolAction.KICK) == "o#k"
    assert xt_action_key(XtCategory.MODERATION, ModerationToolAction.MUTE) == "o#m"
    assert moderation_router.resolve_action(ModerationToolAction.KICK) == "o#k"
    kick = body_from_packet(KickBody, decode_packet("%xt%o%k%1%42%"))
    mute = body_from_packet(MuteBody, decode_packet("%xt%o%m%1%7%"))
    assert isinstance(kick, KickBody) and kick.target_id == 42
    assert isinstance(mute, MuteBody) and mute.target_id == 7
    assert is_staff(ModeratorLevel.MODERATOR)
    assert not is_staff(ModeratorLevel.NONE)


@pytest.mark.asyncio
async def test_kick_and_mute_domain_service() -> None:
    engine = WorldEngine(world_id="1", capacity=20)
    mod = memory_session(
        "mod",
        PlayerRuntime(penguin_id=1, nickname="mod", moderator=ModeratorLevel.MODERATOR),
    )
    target = memory_session("t", PlayerRuntime(penguin_id=2, nickname="target"))
    await engine.attach_session(mod, mod.player)  # type: ignore[arg-type]
    await engine.attach_session(target, target.player)  # type: ignore[arg-type]
    await engine.rooms.join(mod, 100)
    await engine.rooms.join(target, 100)
    assert engine.mod_tools is not None

    mute = await engine.mod_tools.mute(mod, 2)
    assert mute.status is ModerationToolStatus.OK
    assert mute.action is ModerationAction.MUTE
    assert target.player is not None and target.player.muted is True

    kick = await engine.mod_tools.kick(mod, 2)
    assert kick.status is ModerationToolStatus.OK
    assert kick.action is ModerationAction.KICK
    assert target.closed is True
    assert 2 not in engine.players


@pytest.mark.asyncio
async def test_admin_kick_without_actor_session() -> None:
    engine = WorldEngine(world_id="1", capacity=20)
    target = memory_session("t", PlayerRuntime(penguin_id=2, nickname="target"))
    await engine.attach_session(target, target.player)  # type: ignore[arg-type]
    assert engine.mod_tools is not None

    missing = await engine.mod_tools.admin_kick(99, actor_id=1)
    assert missing.status is ModerationToolStatus.TARGET_MISSING

    invalid = await engine.mod_tools.admin_kick(0, actor_id=1)
    assert invalid.status is ModerationToolStatus.INVALID_TARGET

    ok = await engine.mod_tools.admin_kick(2, actor_id=1)
    assert ok.status is ModerationToolStatus.OK
    assert ok.actor_id == 1
    assert target.closed is True


@pytest.mark.asyncio
async def test_mod_tools_denied_for_non_staff() -> None:
    engine = WorldEngine(world_id="1", capacity=20)
    civilian = memory_session("c", PlayerRuntime(penguin_id=1, nickname="civ"))
    target = memory_session("t", PlayerRuntime(penguin_id=2, nickname="target"))
    await engine.attach_session(civilian, civilian.player)  # type: ignore[arg-type]
    await engine.attach_session(target, target.player)  # type: ignore[arg-type]
    assert engine.mod_tools is not None

    denied = await engine.mod_tools.kick(civilian, 2)
    assert denied.status is ModerationToolStatus.DENIED
    assert target.closed is False

    missing = await engine.mod_tools.mute(
        memory_session(
            "m",
            PlayerRuntime(penguin_id=9, nickname="mod", moderator=ModeratorLevel.MODERATOR),
        ),
        99,
    )
    assert missing.status is ModerationToolStatus.TARGET_MISSING


@pytest.mark.asyncio
async def test_o_k_and_o_m_handlers() -> None:
    engine = WorldEngine(world_id="1", capacity=20)
    mod = memory_session(
        "mod",
        PlayerRuntime(penguin_id=1, nickname="mod", moderator=ModeratorLevel.MODERATOR),
    )
    target = memory_session("t", PlayerRuntime(penguin_id=2, nickname="target"))
    await engine.attach_session(mod, mod.player)  # type: ignore[arg-type]
    await engine.attach_session(target, target.player)  # type: ignore[arg-type]
    await engine.rooms.join(mod, 100)
    await engine.rooms.join(target, 100)
    mod.phase = ConnectionPhase.WORLD

    router = build_world_router()
    deps = HandlerDeps().bind(mod, engine)

    ok_mute = await router.dispatch(
        ConnectionPhase.WORLD,
        decode_packet("%xt%o%m%1%2%"),
        deps,
        session=mod,
    )
    assert ok_mute is True
    assert target.player is not None and target.player.muted is True

    ok_kick = await router.dispatch(
        ConnectionPhase.WORLD,
        decode_packet("%xt%o%k%1%2%"),
        deps,
        session=mod,
    )
    assert ok_kick is True
    assert target.closed is True


@pytest.mark.asyncio
async def test_standalone_moderation_tools_service() -> None:
    players: dict[int, object] = {}

    async def disconnect(session: object) -> None:
        session.closed = True  # type: ignore[attr-defined]
        if session.player is not None:  # type: ignore[attr-defined]
            players.pop(session.player.penguin_id, None)  # type: ignore[attr-defined]

    tools = ModerationToolsService(
        find_session=lambda pid: players.get(pid),  # type: ignore[arg-type, return-value]
        disconnect=disconnect,  # type: ignore[arg-type]
        sessions=players,  # type: ignore[arg-type]
    )
    mod = memory_session(
        "m",
        PlayerRuntime(penguin_id=1, nickname="m", moderator=ModeratorLevel.STEALTH),
    )
    target = memory_session("t", PlayerRuntime(penguin_id=2, nickname="t"))
    players[1] = mod
    players[2] = target
    result = await tools.kick(mod, 2)
    assert result.status is ModerationToolStatus.OK
    assert target.closed is True
