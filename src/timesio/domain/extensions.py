"""Trusted in-tree module / plugin registry (startup only).

Times.io deliberately rejects Timeline-style MRO ``extend()`` and runtime
loading of untrusted plugin code. Extension points are typed ports registered
**explicitly at process startup** from in-tree modules, then frozen.

Extension points today:

* chat ``!`` commands → :class:`~timesio.domain.commands.ChatCommandRegistry`
* match rule variants → :class:`~timesio.domain.match.MatchRules`
* moderation tools → named handlers over ``ModerationToolsService``
"""

from __future__ import annotations

from collections.abc import Awaitable, Callable, Mapping
from dataclasses import dataclass, field
from typing import Protocol

from pydantic import BaseModel, ConfigDict, Field, field_validator

from timesio.domain.commands import ChatCommandHandler, ChatCommandRegistry, build_default_commands
from timesio.domain.economy import EconomyService
from timesio.domain.match import MatchRules, StubMatchRules, register_builtin_match_rules
from timesio.domain.match_rules.card_jitsu import CardJitsuMatchRules
from timesio.domain.match_rules.find_four import FindFourMatchRules
from timesio.domain.match_rules.mancala import MancalaMatchRules
from timesio.domain.moderation_tools import ModerationToolResult, ModerationToolsService
from timesio.domain.room import RoomService
from timesio.domain.session import Session
from timesio.enums import (
    ChatCommandName,
    ExtensionKind,
    ExtensionSource,
    MatchRulesKey,
    ModerationAction,
)
from timesio.errors import DomainError

ModToolHandler = Callable[["ModToolContext"], Awaitable[ModerationToolResult]]


class ExtensionError(DomainError):
    """Module-registry failure (duplicate id, frozen register, bad source)."""


class ExtensionManifest(BaseModel):
    """Pydantic boundary DTO for one trusted in-tree extension module."""

    model_config = ConfigDict(frozen=True)

    extension_id: str = Field(min_length=1, max_length=96)
    kind: ExtensionKind
    title: str = Field(min_length=1, max_length=128)
    version: int = Field(default=1, ge=1)
    description: str = Field(default="", max_length=512)
    source: ExtensionSource = ExtensionSource.IN_TREE
    entry_key: str = Field(
        default="",
        max_length=64,
        description="Command name, rules_key, or mod-tool action key.",
    )

    @field_validator("extension_id")
    @classmethod
    def _normalize_id(cls, value: str) -> str:
        text = value.strip()
        if not text:
            raise ValueError("extension_id must be non-empty")
        return text

    @field_validator("entry_key")
    @classmethod
    def _normalize_entry_key(cls, value: str) -> str:
        return value.strip().lower()


@dataclass(frozen=True, slots=True)
class ModToolContext:
    """One named moderation-tool invocation from the module registry."""

    tools: ModerationToolsService
    actor: Session
    target_id: int
    action: ModerationAction


@dataclass(frozen=True, slots=True)
class ModToolDispatchResult:
    """Thin wrapper so callers can tell registry miss vs tool outcome."""

    found: bool
    result: ModerationToolResult | None = None


class ExtensionModule(Protocol):
    """OOP port: one trusted in-tree module that registers into a host."""

    @property
    def manifest(self) -> ExtensionManifest: ...

    def register(self, registry: ModuleRegistry) -> None: ...


@dataclass
class ModuleRegistry:
    """Startup-only registry for independent extension points.

    Call :meth:`freeze` after bootstrap. Late registration raises
    :class:`ExtensionError`. This type never imports arbitrary paths or loads
    user-supplied plugin code.
    """

    commands: ChatCommandRegistry | None = None
    mod_tools: ModerationToolsService | None = None
    _match_rules: dict[str, MatchRules] = field(default_factory=dict, repr=False)
    _mod_handlers: dict[str, ModToolHandler] = field(default_factory=dict, repr=False)
    _modules: dict[str, ExtensionManifest] = field(default_factory=dict, repr=False)
    _entries: list[ExtensionManifest] = field(default_factory=list, repr=False)
    _frozen: bool = field(default=False, repr=False)

    @property
    def frozen(self) -> bool:
        return self._frozen

    def manifests(self) -> tuple[ExtensionManifest, ...]:
        return tuple(self._entries)

    def module_ids(self) -> tuple[str, ...]:
        return tuple(sorted(self._modules))

    def match_rules_keys(self) -> tuple[str, ...]:
        return tuple(sorted(self._match_rules))

    def mod_tool_names(self) -> tuple[str, ...]:
        return tuple(sorted(self._mod_handlers))

    def _ensure_open(self) -> None:
        if self._frozen:
            raise ExtensionError("module registry is frozen; registration is startup-only")

    def _require_in_tree(self, manifest: ExtensionManifest) -> None:
        if manifest.source is not ExtensionSource.IN_TREE:
            raise ExtensionError(
                f"refusing non-in-tree extension source={manifest.source!r} "
                f"for {manifest.extension_id!r}"
            )

    def _record(self, manifest: ExtensionManifest) -> None:
        self._require_in_tree(manifest)
        if manifest.extension_id in self._modules:
            raise ExtensionError(f"duplicate extension_id: {manifest.extension_id!r}")
        self._modules[manifest.extension_id] = manifest
        self._entries.append(manifest)

    def register_module(self, module: ExtensionModule) -> ExtensionManifest:
        """Record ``module.manifest`` then let the module register its ports."""
        self._ensure_open()
        manifest = module.manifest
        self._record(manifest)
        module.register(self)
        return manifest

    def register_chat_command(
        self,
        name: str | ChatCommandName,
        handler: ChatCommandHandler,
        *,
        manifest: ExtensionManifest | None = None,
    ) -> None:
        """Mount a ``!`` command onto the bound :class:`ChatCommandRegistry`."""
        self._ensure_open()
        if self.commands is None:
            raise ExtensionError("no ChatCommandRegistry bound for chat_command registration")
        key = self.commands.normalize_name(name)
        if manifest is None:
            manifest = ExtensionManifest(
                extension_id=f"timesio.chat.command.{key}",
                kind=ExtensionKind.CHAT_COMMAND,
                title=f"Chat command !{key}",
                entry_key=key,
            )
        elif manifest.kind is not ExtensionKind.CHAT_COMMAND:
            raise ExtensionError(
                f"manifest kind {manifest.kind!r} is not {ExtensionKind.CHAT_COMMAND!r}"
            )
        if manifest.extension_id not in self._modules:
            self._record(manifest)
        self.commands.register(name, handler)

    def register_match_rules(
        self,
        key: str,
        rules: MatchRules,
        *,
        manifest: ExtensionManifest | None = None,
        replace: bool = False,
    ) -> None:
        """Register a trusted match-rule variant (``WaddleDefinition.rules_key``)."""
        self._ensure_open()
        rules_key = key.strip().lower()
        if not rules_key:
            raise ExtensionError("match rules key must be non-empty")
        if rules_key in self._match_rules and not replace:
            raise ExtensionError(f"duplicate match rules key: {rules_key!r}")
        if manifest is None:
            manifest = ExtensionManifest(
                extension_id=f"timesio.match.rules.{rules_key}",
                kind=ExtensionKind.MATCH_RULES,
                title=f"Match rules '{rules_key}'",
                entry_key=rules_key,
            )
        elif manifest.kind is not ExtensionKind.MATCH_RULES:
            raise ExtensionError(
                f"manifest kind {manifest.kind!r} is not {ExtensionKind.MATCH_RULES!r}"
            )
        if manifest.extension_id not in self._modules:
            self._record(manifest)
        self._match_rules[rules_key] = rules
        # Keep module-level ``get_match_rules`` fallback in sync for direct callers.
        register_builtin_match_rules(rules_key, rules, replace=True)

    def register_mod_tool(
        self,
        name: str | ModerationAction,
        handler: ModToolHandler,
        *,
        manifest: ExtensionManifest | None = None,
        replace: bool = False,
    ) -> None:
        """Register a named moderation-tool handler (kick / mute / later tools)."""
        self._ensure_open()
        key = name.value if isinstance(name, ModerationAction) else name.strip().lower()
        if not key:
            raise ExtensionError("mod tool name must be non-empty")
        if key in self._mod_handlers and not replace:
            raise ExtensionError(f"duplicate mod tool: {key!r}")
        if manifest is None:
            manifest = ExtensionManifest(
                extension_id=f"timesio.mod.tool.{key}",
                kind=ExtensionKind.MOD_TOOL,
                title=f"Mod tool '{key}'",
                entry_key=key,
            )
        elif manifest.kind is not ExtensionKind.MOD_TOOL:
            raise ExtensionError(
                f"manifest kind {manifest.kind!r} is not {ExtensionKind.MOD_TOOL!r}"
            )
        # Bundle modules may already have recorded a parent manifest; per-tool
        # manifests still need their own record when ids differ.
        if manifest.extension_id not in self._modules:
            self._record(manifest)
        self._mod_handlers[key] = handler

    def get_match_rules(self, key: str) -> MatchRules:
        """Resolve ``rules_key``; unknown keys fall back to :class:`StubMatchRules`."""
        rules = self._match_rules.get(key.strip().lower())
        if rules is None:
            return StubMatchRules()
        return rules

    def has_match_rules(self, key: str) -> bool:
        return key.strip().lower() in self._match_rules

    async def dispatch_mod_tool(
        self,
        name: str | ModerationAction,
        *,
        actor: Session,
        target_id: int,
        tools: ModerationToolsService | None = None,
    ) -> ModToolDispatchResult:
        """Invoke a registered mod-tool handler; ``found=False`` if missing."""
        key = name.value if isinstance(name, ModerationAction) else name.strip().lower()
        handler = self._mod_handlers.get(key)
        if handler is None:
            return ModToolDispatchResult(found=False)
        service = tools if tools is not None else self.mod_tools
        if service is None:
            raise ExtensionError("no ModerationToolsService bound for mod tool dispatch")
        action = name if isinstance(name, ModerationAction) else ModerationAction(key)
        result = await handler(
            ModToolContext(tools=service, actor=actor, target_id=target_id, action=action)
        )
        return ModToolDispatchResult(found=True, result=result)

    def freeze(self) -> None:
        """Seal the registry after startup bootstrap."""
        self._frozen = True

    def as_rules_lookup(self) -> Callable[[str], MatchRules]:
        """Callable suitable for :class:`~timesio.domain.match.MatchService`."""
        return self.get_match_rules


@dataclass(slots=True)
class BuiltinMatchRulesModule:
    """In-tree stub match rules (``rules_key='stub'``)."""

    @property
    def manifest(self) -> ExtensionManifest:
        return ExtensionManifest(
            extension_id="timesio.match.rules.stub",
            kind=ExtensionKind.MATCH_RULES,
            title="Stub match rules",
            version=1,
            description="Deterministic MVP MatchRules used by default waddles.",
            entry_key=MatchRulesKey.STUB.value,
        )

    def register(self, registry: ModuleRegistry) -> None:
        registry.register_match_rules(
            MatchRulesKey.STUB.value,
            StubMatchRules(),
            manifest=self.manifest,
            replace=True,
        )


@dataclass(slots=True)
class BuiltinFindFourMatchRulesModule:
    """In-tree Find Four rules (``rules_key='find_four'``) for Coffee Shop tables."""

    @property
    def manifest(self) -> ExtensionManifest:
        return ExtensionManifest(
            extension_id="timesio.match.rules.find_four",
            kind=ExtensionKind.MATCH_RULES,
            title="Find Four match rules",
            version=1,
            description="7×6 Connect Four MatchRules bound to Coffee Shop tables.",
            entry_key=MatchRulesKey.FIND_FOUR.value,
        )

    def register(self, registry: ModuleRegistry) -> None:
        registry.register_match_rules(
            MatchRulesKey.FIND_FOUR.value,
            FindFourMatchRules(),
            manifest=self.manifest,
            replace=True,
        )


@dataclass(slots=True)
class BuiltinMancalaMatchRulesModule:
    """In-tree Mancala rules (``rules_key='mancala'``) for Book Room tables."""

    @property
    def manifest(self) -> ExtensionManifest:
        return ExtensionManifest(
            extension_id="timesio.match.rules.mancala",
            kind=ExtensionKind.MATCH_RULES,
            title="Mancala match rules",
            version=1,
            description="2×6 Kalah MatchRules bound to Book Room tables.",
            entry_key=MatchRulesKey.MANCALA.value,
        )

    def register(self, registry: ModuleRegistry) -> None:
        registry.register_match_rules(
            MatchRulesKey.MANCALA.value,
            MancalaMatchRules(),
            manifest=self.manifest,
            replace=True,
        )


@dataclass(slots=True)
class BuiltinCardJitsuMatchRulesModule:
    """In-tree Card-Jitsu mat rules stub (``rules_key='card_jitsu'``)."""

    @property
    def manifest(self) -> ExtensionManifest:
        return ExtensionManifest(
            extension_id="timesio.match.rules.card_jitsu",
            kind=ExtensionKind.MATCH_RULES,
            title="Card-Jitsu match rules stub",
            version=1,
            description=(
                "Thin elemental RPS MatchRules for Dojo / Sensei / igloo mats; "
                "full deal/power engines stay deferred."
            ),
            entry_key=MatchRulesKey.CARD_JITSU.value,
        )

    def register(self, registry: ModuleRegistry) -> None:
        registry.register_match_rules(
            MatchRulesKey.CARD_JITSU.value,
            CardJitsuMatchRules(),
            manifest=self.manifest,
            replace=True,
        )


@dataclass(slots=True)
class BuiltinModToolsModule:
    """In-tree kick / mute tools over :class:`ModerationToolsService`."""

    @property
    def manifest(self) -> ExtensionManifest:
        return ExtensionManifest(
            extension_id="timesio.mod.tools.builtin",
            kind=ExtensionKind.MOD_TOOL,
            title="Built-in moderation tools",
            version=1,
            description="Registers kick + mute handlers on the module registry.",
            entry_key="kick,mute",
        )

    def register(self, registry: ModuleRegistry) -> None:
        async def kick(ctx: ModToolContext) -> ModerationToolResult:
            return await ctx.tools.kick(ctx.actor, ctx.target_id)

        async def mute(ctx: ModToolContext) -> ModerationToolResult:
            return await ctx.tools.mute(ctx.actor, ctx.target_id)

        registry.register_mod_tool(
            ModerationAction.KICK,
            kick,
            manifest=ExtensionManifest(
                extension_id="timesio.mod.tool.kick",
                kind=ExtensionKind.MOD_TOOL,
                title="Kick",
                entry_key="kick",
            ),
        )
        registry.register_mod_tool(
            ModerationAction.MUTE,
            mute,
            manifest=ExtensionManifest(
                extension_id="timesio.mod.tool.mute",
                kind=ExtensionKind.MOD_TOOL,
                title="Mute",
                entry_key="mute",
            ),
        )


@dataclass(slots=True)
class BuiltinChatCommandsModule:
    """Records built-in ``!`` commands already mounted on ``ChatCommandRegistry``.

    Does not re-register handlers — :func:`build_default_commands` owns that.
    This module exists so the startup registry lists chat commands as first-class
    extension entries (same clarity bar as match rules / mod tools).
    """

    @property
    def manifest(self) -> ExtensionManifest:
        return ExtensionManifest(
            extension_id="timesio.chat.commands.builtin",
            kind=ExtensionKind.CHAT_COMMAND,
            title="Built-in chat commands",
            version=1,
            description="help / id / ping / coins via ChatCommandRegistry.",
            entry_key="help,id,ping,coins",
        )

    def register(self, registry: ModuleRegistry) -> None:
        del registry  # manifests recorded by ModuleRegistry.register_module


def _record_builtin_command_manifests(registry: ModuleRegistry) -> None:
    """Emit one manifest per built-in command name already on the command registry."""
    if registry.commands is None:
        return
    for name in registry.commands.names():
        extension_id = f"timesio.chat.command.{name}"
        if extension_id in registry._modules:
            continue
        registry._record(
            ExtensionManifest(
                extension_id=extension_id,
                kind=ExtensionKind.CHAT_COMMAND,
                title=f"Chat command !{name}",
                entry_key=name,
            )
        )


def build_default_module_registry(
    *,
    rooms: RoomService | None = None,
    economy: EconomyService | None = None,
    commands: ChatCommandRegistry | None = None,
    mod_tools: ModerationToolsService | None = None,
    modules: Mapping[str, ExtensionModule] | None = None,
    include_builtins: bool = True,
    freeze: bool = True,
) -> ModuleRegistry:
    """Compose the trusted startup registry (builtins + optional extra modules).

    Extra modules are registered by explicit mapping — never by filesystem
    discovery or dynamic import of user paths.
    """
    command_registry = commands
    if command_registry is None:
        command_registry = build_default_commands(rooms=rooms, economy=economy)

    registry = ModuleRegistry(commands=command_registry, mod_tools=mod_tools)

    if include_builtins:
        # Chat: record the aggregate module, then per-command manifests.
        registry.register_module(BuiltinChatCommandsModule())
        _record_builtin_command_manifests(registry)
        # Match + mod tools: real port registration (one module per rules_key).
        registry.register_module(BuiltinMatchRulesModule())
        registry.register_module(BuiltinFindFourMatchRulesModule())
        registry.register_module(BuiltinMancalaMatchRulesModule())
        registry.register_module(BuiltinCardJitsuMatchRulesModule())
        registry.register_module(BuiltinModToolsModule())

    if modules:
        for module in modules.values():
            registry.register_module(module)

    if freeze:
        registry.freeze()
    return registry


__all__ = [
    "BuiltinCardJitsuMatchRulesModule",
    "BuiltinChatCommandsModule",
    "BuiltinFindFourMatchRulesModule",
    "BuiltinMancalaMatchRulesModule",
    "BuiltinMatchRulesModule",
    "BuiltinModToolsModule",
    "ExtensionError",
    "ExtensionManifest",
    "ExtensionModule",
    "ModToolContext",
    "ModToolDispatchResult",
    "ModToolHandler",
    "ModuleRegistry",
    "build_default_module_registry",
]
