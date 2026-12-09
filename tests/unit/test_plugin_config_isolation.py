"""Plugin config enable/list + crash isolation (TI-65)."""

from __future__ import annotations

from collections.abc import Mapping, MutableMapping
from dataclasses import dataclass
from pathlib import Path

import pytest

from timesio.domain.commands import ChatCommandContext, ChatCommandResult, build_default_commands
from timesio.domain.extensions import (
    ExtensionError,
    ExtensionManifest,
    IsolatedMatchRules,
    ModToolContext,
    ModuleRegistry,
    build_default_module_registry,
)
from timesio.domain.match import MatchInputResult, MatchService, WaddleDefinition
from timesio.domain.moderation_tools import ModerationToolResult, ModerationToolsService
from timesio.domain.player import PlayerRuntime
from timesio.domain.plugin_config import (
    PluginConfig,
    PluginConfigError,
    PluginModuleSpec,
    load_plugin_config_file,
    parse_plugin_modules_csv,
    plugin_config_from_mapping,
    resolve_plugin_config,
)
from timesio.domain.room import RoomDefinition, RoomService
from timesio.domain.session import memory_session
from timesio.domain.world import WorldEngine
from timesio.enums import (
    ChatCommandStatus,
    ExtensionKind,
    MatchFailureKind,
    MatchKind,
    ModerationAction,
    ModerationToolStatus,
    ModeratorLevel,
)
from timesio.extensions.catalog import known_in_tree_module_keys, modules_from_plugin_config
from timesio.infra.config import Settings


def _rooms() -> RoomService:
    svc = RoomService()
    svc.register(RoomDefinition(internal_id=1, ext_id=100, name="town", max_users=20))
    return svc


def _player(pid: int, **kwargs: object) -> PlayerRuntime:
    return PlayerRuntime(penguin_id=pid, nickname=f"p{pid}", **kwargs)  # type: ignore[arg-type]


@dataclass(slots=True)
class RaisingOnRegisterModule:
    """Trusted-shaped module that explodes during register()."""

    @property
    def manifest(self) -> ExtensionManifest:
        return ExtensionManifest(
            extension_id="timesio.test.raising.register",
            kind=ExtensionKind.CHAT_COMMAND,
            title="Raising register",
            entry_key="boom",
        )

    def register(self, registry: ModuleRegistry) -> None:
        del registry
        raise RuntimeError("plugin register boom")


@dataclass(slots=True)
class RaisingChatCommandModule:
    """Registers a chat command whose handler always raises."""

    @property
    def manifest(self) -> ExtensionManifest:
        return ExtensionManifest(
            extension_id="timesio.test.raising.chat",
            kind=ExtensionKind.CHAT_COMMAND,
            title="Raising chat",
            entry_key="boomcmd",
        )

    def register(self, registry: ModuleRegistry) -> None:
        async def boom(ctx: ChatCommandContext) -> ChatCommandResult:
            del ctx
            raise RuntimeError("plugin dispatch boom")

        registry.register_chat_command("boomcmd", boom, manifest=self.manifest)


@dataclass(slots=True)
class RaisingMatchRules:
    def initial_state(self, seat_count: int) -> MutableMapping[str, object]:
        return {"scores": {i: 0 for i in range(seat_count)}, "boom": True}

    def apply_input(
        self,
        state: MutableMapping[str, object],
        *,
        seat_index: int,
        penguin_id: int,
        move: str,
    ) -> MatchInputResult:
        del state, seat_index, penguin_id, move
        raise RuntimeError("match rules boom")

    def forfeit(
        self,
        state: MutableMapping[str, object],
        *,
        seat_index: int,
        penguin_id: int,
    ) -> MatchInputResult:
        del state, seat_index, penguin_id
        raise RuntimeError("match forfeit boom")

    def wire_state(self, state: Mapping[str, object]) -> tuple[object, ...]:
        del state
        raise RuntimeError("wire boom")


@dataclass(slots=True)
class RaisingModToolModule:
    @property
    def manifest(self) -> ExtensionManifest:
        return ExtensionManifest(
            extension_id="timesio.test.raising.mod",
            kind=ExtensionKind.MOD_TOOL,
            title="Raising mod",
            entry_key="kick",
        )

    def register(self, registry: ModuleRegistry) -> None:
        async def boom(ctx: ModToolContext) -> ModerationToolResult:
            del ctx
            raise RuntimeError("mod tool boom")

        registry.register_mod_tool(
            ModerationAction.KICK,
            boom,
            manifest=ExtensionManifest(
                extension_id="timesio.mod.tool.kick",
                kind=ExtensionKind.MOD_TOOL,
                title="Kick boom",
                entry_key="kick",
            ),
            replace=True,
        )


def test_parse_plugin_modules_csv_and_mapping() -> None:
    cfg = parse_plugin_modules_csv("echo, echo, other")
    assert cfg.enabled_keys() == ("echo", "other")
    mapped = plugin_config_from_mapping(
        {
            "modules": [
                {"key": "echo", "enabled": True},
                {"key": "other", "enabled": False},
            ]
        }
    )
    assert mapped.enabled_keys() == ("echo",)


def test_load_plugin_config_toml(tmp_path: Path) -> None:
    path = tmp_path / "plugins.toml"
    path.write_text(
        '[[modules]]\nkey = "echo"\nenabled = true\n\n'
        '[[modules]]\nkey = "other"\nenabled = false\n',
        encoding="utf-8",
    )
    cfg = load_plugin_config_file(path)
    assert cfg.enabled_keys() == ("echo",)


def test_resolve_plugin_config_merges_csv_over_file(tmp_path: Path) -> None:
    path = tmp_path / "plugins.toml"
    path.write_text('[[modules]]\nkey = "echo"\nenabled = false\n', encoding="utf-8")
    cfg = resolve_plugin_config(path=path, modules_csv="echo")
    assert cfg.enabled_keys() == ("echo",)


def test_plugin_module_spec_rejects_path_keys() -> None:
    from pydantic import ValidationError

    with pytest.raises(ValidationError):
        PluginModuleSpec(key="../evil")
    with pytest.raises(ValidationError):
        PluginModuleSpec(key="foo/bar")


def test_unknown_catalog_key_rejected() -> None:
    assert "echo" in known_in_tree_module_keys()
    with pytest.raises(PluginConfigError, match="unknown"):
        modules_from_plugin_config(PluginConfig(modules=(PluginModuleSpec(key="nope"),)))


def test_config_loads_echo_module_into_registry() -> None:
    rooms = _rooms()
    commands = build_default_commands(rooms=rooms)
    registry = build_default_module_registry(
        commands=commands,
        plugin_config=parse_plugin_modules_csv("echo"),
        freeze=True,
    )
    assert registry.frozen is True
    assert "echo" in commands.names()
    assert "timesio.chat.command.echo" in registry.module_ids()


def test_settings_resolved_plugin_config_csv() -> None:
    settings = Settings(plugin_modules="echo")
    assert settings.resolved_plugin_config().enabled_keys() == ("echo",)


def test_world_engine_honors_plugin_config() -> None:
    engine = WorldEngine(
        world_id="blizzard",
        capacity=20,
        plugin_config=parse_plugin_modules_csv("echo"),
        seed_builtin_waddles=False,
        seed_builtin_tables=False,
        seed_builtin_games=False,
    )
    assert engine.extensions is not None
    assert engine.extensions.frozen is True
    assert engine.chat is not None
    assert "echo" in engine.chat.commands.names()


@dataclass(slots=True)
class OkManifestOnlyModule:
    @property
    def manifest(self) -> ExtensionManifest:
        return ExtensionManifest(
            extension_id="timesio.test.ok",
            kind=ExtensionKind.MATCH_RULES,
            title="ok",
            entry_key="ok",
        )

    def register(self, registry: ModuleRegistry) -> None:
        del registry


def test_raising_plugin_register_does_not_take_down_registry() -> None:
    rooms = _rooms()
    commands = build_default_commands(rooms=rooms)
    registry = ModuleRegistry(commands=commands, isolate=True)
    result = registry.register_module(RaisingOnRegisterModule())
    assert result is None
    assert "timesio.test.raising.register" in registry.failed_module_ids()
    assert "timesio.test.raising.register" not in registry.module_ids()
    # Host still works: later modules + freeze.
    assert registry.register_module(OkManifestOnlyModule()) is not None
    registry.freeze()
    assert registry.frozen is True
    with pytest.raises(ExtensionError, match="frozen"):
        registry.register_module(RaisingOnRegisterModule())


@pytest.mark.asyncio
async def test_raising_chat_dispatch_fail_closed() -> None:
    rooms = _rooms()
    commands = build_default_commands(rooms=rooms)
    registry = build_default_module_registry(
        commands=commands,
        modules={"boom": RaisingChatCommandModule()},
        freeze=True,
    )
    session = memory_session("s", _player(1))
    result = await commands.dispatch(session, "!boomcmd x")
    assert result.status is ChatCommandStatus.ERROR
    assert result.reply is None
    # Built-ins still work after a bad extension dispatch.
    ping = await commands.dispatch(session, "!ping")
    assert ping.status is ChatCommandStatus.OK
    assert ping.reply == "pong"
    assert registry.frozen is True


def test_raising_match_rules_dispatch_fail_closed() -> None:
    registry = ModuleRegistry(isolate=True)
    registry.register_match_rules("boom", RaisingMatchRules())
    registry.freeze()
    rules = registry.get_match_rules("boom")
    assert isinstance(rules, IsolatedMatchRules)
    state = rules.initial_state(2)
    outcome = rules.apply_input(state, seat_index=0, penguin_id=1, move="x")
    assert outcome.accepted is False
    assert outcome.reason is MatchFailureKind.INVALID_MOVE
    assert rules.wire_state(state) == ()

    rooms = _rooms()
    matches = MatchService(rooms=rooms, rules_lookup=registry.as_rules_lookup())
    match = matches.register(
        WaddleDefinition(
            waddle_id=9,
            room_ext_id=100,
            seat_count=2,
            kind=MatchKind.WADDLE,
            rules_key="boom",
        )
    )
    assert isinstance(match.rules, IsolatedMatchRules)


@pytest.mark.asyncio
async def test_raising_mod_tool_dispatch_fail_closed() -> None:
    from timesio.domain.session import Session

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
        include_builtins=True,
        freeze=False,
    )
    # Replace builtin kick with a raising handler via module register_mod_tool.
    boom = RaisingModToolModule()
    boom.register(registry)
    registry.freeze()

    result = await registry.dispatch_mod_tool(ModerationAction.KICK, actor=actor, target_id=2)
    assert result.found is True
    assert result.result is not None
    assert result.result.status is ModerationToolStatus.DENIED
    # Target still connected — fail closed did not apply kick.
    assert 2 in sessions


def test_isolate_false_propagates_register_error() -> None:
    registry = ModuleRegistry(commands=build_default_commands(rooms=_rooms()), isolate=False)
    with pytest.raises(RuntimeError, match="plugin register boom"):
        registry.register_module(RaisingOnRegisterModule())
