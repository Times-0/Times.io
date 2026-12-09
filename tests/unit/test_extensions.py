"""Trusted startup module / plugin registry foundation."""

from __future__ import annotations

from collections.abc import Mapping, MutableMapping
from dataclasses import dataclass

import pytest
from pydantic import ValidationError

from timesio.domain.commands import ChatCommandContext, ChatCommandResult, build_default_commands
from timesio.domain.extensions import (
    ExtensionError,
    ExtensionManifest,
    ModuleRegistry,
    build_default_module_registry,
)
from timesio.domain.match import (
    MatchInputResult,
    MatchService,
    WaddleDefinition,
    get_match_rules,
)
from timesio.domain.moderation_tools import ModerationToolsService
from timesio.domain.player import PlayerRuntime
from timesio.domain.room import RoomDefinition, RoomService
from timesio.domain.session import Session, memory_session
from timesio.domain.world import WorldEngine
from timesio.enums import (
    ChatCommandStatus,
    ExtensionKind,
    ExtensionSource,
    MatchKind,
    ModerationAction,
    ModerationToolStatus,
    ModeratorLevel,
)
from timesio.extensions.example_echo import EchoChatCommandModule


def _rooms() -> RoomService:
    svc = RoomService()
    svc.register(RoomDefinition(internal_id=1, ext_id=100, name="town", max_users=20))
    return svc


def _player(pid: int, **kwargs: object) -> PlayerRuntime:
    return PlayerRuntime(penguin_id=pid, nickname=f"p{pid}", **kwargs)  # type: ignore[arg-type]


@dataclass
class AlwaysWinRules:
    """Tiny MatchRules variant for registry tests."""

    def initial_state(self, seat_count: int) -> MutableMapping[str, object]:
        return {
            "scores": {i: 0 for i in range(seat_count)},
            "turn": 0,
            "finished": False,
            "winner_seat": None,
        }

    def apply_input(
        self,
        state: MutableMapping[str, object],
        *,
        seat_index: int,
        penguin_id: int,
        move: str,
    ) -> MatchInputResult:
        del penguin_id, move
        scores = {i: (10 if i == seat_index else 0) for i in range(len(state["scores"]))}  # type: ignore[arg-type]
        state["scores"] = scores
        state["finished"] = True
        state["winner_seat"] = seat_index
        return MatchInputResult(
            accepted=True,
            finished=True,
            state_payload=self.wire_state(state),
            scores=scores,
        )

    def forfeit(
        self,
        state: MutableMapping[str, object],
        *,
        seat_index: int,
        penguin_id: int,
    ) -> MatchInputResult:
        del penguin_id
        state["finished"] = True
        state["winner_seat"] = None
        return MatchInputResult(accepted=True, finished=True, scores={seat_index: 0})

    def wire_state(self, state: Mapping[str, object]) -> tuple[object, ...]:
        scores_raw = state["scores"]
        assert isinstance(scores_raw, dict)
        return tuple(int(scores_raw[i]) for i in sorted(scores_raw, key=int))


def test_default_registry_builtins_and_freeze() -> None:
    rooms = _rooms()
    commands = build_default_commands(rooms=rooms)
    registry = build_default_module_registry(commands=commands, freeze=True)

    assert registry.frozen is True
    assert "stub" in registry.match_rules_keys()
    assert "find_four" in registry.match_rules_keys()
    assert "mancala" in registry.match_rules_keys()
    assert "card_jitsu" in registry.match_rules_keys()
    assert "card_jitsu_fire" in registry.match_rules_keys()
    assert "card_jitsu_water" in registry.match_rules_keys()
    assert "sled" in registry.match_rules_keys()
    assert "treasure_hunt" in registry.match_rules_keys()
    assert registry.has_match_rules("stub")
    assert registry.has_match_rules("find_four")
    assert registry.has_match_rules("mancala")
    assert registry.has_match_rules("card_jitsu")
    assert registry.has_match_rules("card_jitsu_fire")
    assert registry.has_match_rules("card_jitsu_water")
    assert registry.has_match_rules("sled")
    assert registry.has_match_rules("treasure_hunt")
    assert set(registry.mod_tool_names()) >= {"kick", "mute"}
    ids = set(registry.module_ids())
    assert "timesio.chat.commands.builtin" in ids
    assert "timesio.match.rules.stub" in ids
    assert "timesio.match.rules.find_four" in ids
    assert "timesio.match.rules.mancala" in ids
    assert "timesio.match.rules.card_jitsu" in ids
    assert "timesio.match.rules.card_jitsu_fire" in ids
    assert "timesio.match.rules.card_jitsu_water" in ids
    assert "timesio.match.rules.sled" in ids
    assert "timesio.match.rules.treasure_hunt" in ids
    assert "timesio.mod.tool.kick" in ids
    assert "timesio.chat.command.help" in ids
    assert all(m.source is ExtensionSource.IN_TREE for m in registry.manifests())


def test_freeze_rejects_late_registration() -> None:
    registry = build_default_module_registry(
        commands=build_default_commands(rooms=_rooms()),
        freeze=True,
    )
    with pytest.raises(ExtensionError, match="frozen"):
        registry.register_match_rules("late", AlwaysWinRules())


def test_freeze_rejects_late_module() -> None:
    registry = ModuleRegistry(commands=build_default_commands(rooms=_rooms()))
    registry.freeze()
    with pytest.raises(ExtensionError, match="frozen"):
        registry.register_module(EchoChatCommandModule())


def test_refuses_non_in_tree_source() -> None:
    registry = ModuleRegistry(commands=build_default_commands(rooms=_rooms()))
    bad = ExtensionManifest.model_construct(
        extension_id="evil.plugin",
        kind=ExtensionKind.CHAT_COMMAND,
        title="Nope",
        version=1,
        description="",
        source="user_path",  # type: ignore[arg-type]
        entry_key="x",
    )
    with pytest.raises(ExtensionError, match="non-in-tree"):
        registry._record(bad)


def test_duplicate_extension_id_rejected() -> None:
    registry = ModuleRegistry(commands=build_default_commands(rooms=_rooms()))
    registry.register_module(EchoChatCommandModule())
    with pytest.raises(ExtensionError, match="duplicate"):
        registry.register_module(EchoChatCommandModule())


@pytest.mark.asyncio
async def test_echo_module_registers_chat_command() -> None:
    rooms = _rooms()
    commands = build_default_commands(rooms=rooms)
    registry = build_default_module_registry(
        commands=commands,
        modules={"echo": EchoChatCommandModule()},
        freeze=True,
    )
    assert "echo" in commands.names()
    assert "timesio.chat.command.echo" in registry.module_ids()
    session = memory_session("s", _player(1))
    result = await commands.dispatch(session, "!echo hello world")
    assert result.status is ChatCommandStatus.OK
    assert result.reply == "hello world"


@pytest.mark.asyncio
async def test_register_chat_command_port_directly() -> None:
    rooms = _rooms()
    commands = build_default_commands(rooms=rooms)
    registry = ModuleRegistry(commands=commands)

    async def shout(ctx: ChatCommandContext) -> ChatCommandResult:
        return ChatCommandResult(
            status=ChatCommandStatus.OK,
            name="shout",
            reply="!".join(ctx.args),
        )

    registry.register_chat_command("shout", shout)
    registry.freeze()
    session = memory_session("s", _player(1))
    result = await commands.dispatch(session, "!shout a b")
    assert result.reply == "a!b"


def test_match_rules_extension_wires_into_match_service() -> None:
    rooms = _rooms()
    registry = ModuleRegistry()
    rules = AlwaysWinRules()
    registry.register_match_rules("always_win", rules)
    registry.freeze()

    matches = MatchService(rooms=rooms, rules_lookup=registry.as_rules_lookup())
    match = matches.register(
        WaddleDefinition(
            waddle_id=42,
            room_ext_id=100,
            seat_count=2,
            kind=MatchKind.WADDLE,
            rules_key="always_win",
        )
    )
    from timesio.domain.extensions import IsolatedMatchRules

    assert isinstance(match.rules, IsolatedMatchRules)
    assert match.rules.inner is rules
    loaded = registry.get_match_rules("always_win")
    assert isinstance(loaded, IsolatedMatchRules)
    assert loaded.inner is rules
    assert type(registry.get_match_rules("missing")).__name__ == "StubMatchRules"
    global_rules = get_match_rules("always_win")
    assert isinstance(global_rules, IsolatedMatchRules)
    assert global_rules.inner is rules


@pytest.mark.asyncio
async def test_mod_tool_dispatch_kick_mute() -> None:
    rooms = _rooms()
    sessions: dict[int, Session] = {}

    async def disconnect(session: Session) -> None:
        if session.player is not None:
            sessions.pop(session.player.penguin_id, None)

    tools = ModerationToolsService(
        find_session=lambda pid: sessions.get(pid),
        disconnect=disconnect,
        sessions=sessions,
    )
    actor = memory_session("a", _player(1, moderator=ModeratorLevel.MODERATOR))
    target = memory_session("t", _player(2))
    sessions[1] = actor
    sessions[2] = target

    registry = build_default_module_registry(
        commands=build_default_commands(rooms=rooms),
        mod_tools=tools,
        freeze=True,
    )

    kicked = await registry.dispatch_mod_tool(
        ModerationAction.KICK,
        actor=actor,
        target_id=2,
    )
    assert kicked.found is True
    assert kicked.result is not None
    assert kicked.result.status is ModerationToolStatus.OK

    target2 = memory_session("t2", _player(3))
    sessions[3] = target2
    muted = await registry.dispatch_mod_tool("mute", actor=actor, target_id=3)
    assert muted.found is True
    assert target2.player is not None
    assert target2.player.muted is True

    missing = await registry.dispatch_mod_tool("ban", actor=actor, target_id=3)
    assert missing.found is False


def test_world_engine_exposes_frozen_extensions() -> None:
    engine = WorldEngine(world_id="blizzard", capacity=50)
    assert engine.extensions is not None
    assert engine.extensions.frozen is True
    assert engine.extensions.has_match_rules("stub")
    assert engine.matches is not None
    seeded = engine.matches.get(1)
    assert seeded is not None
    from timesio.domain.extensions import unwrap_match_rules

    assert type(unwrap_match_rules(seeded.rules)).__name__ == "StubMatchRules"


def test_manifest_rejects_empty_id() -> None:
    with pytest.raises(ValidationError):
        ExtensionManifest(
            extension_id="  ",
            kind=ExtensionKind.MATCH_RULES,
            title="x",
        )


def test_chat_command_requires_bound_registry() -> None:
    registry = ModuleRegistry()

    async def noop(ctx: ChatCommandContext) -> ChatCommandResult:
        del ctx
        return ChatCommandResult(status=ChatCommandStatus.OK, name="x")

    with pytest.raises(ExtensionError, match="ChatCommandRegistry"):
        registry.register_chat_command("x", noop)
