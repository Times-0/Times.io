# Plugin / module registry foundation

**Status:** trusted startup registry (no untrusted dynamic loading)  
**Date:** 2026-12-08 (America/Los_Angeles)  
**Constraint:** Apache-2.0 clean-room — no Timeline MRO `extend()`, no runtime import of user plugin paths.

## Why this exists

Timeline plugins mutate Engine/Penguin MRO and hot-load modules. Times.io replaces that with **typed extension points** and an explicit **startup-only** :class:`~timesio.domain.extensions.ModuleRegistry`.

Independent ports today:

| Kind (`ExtensionKind`) | Mount point |
|------------------------|-------------|
| `chat_command` | :class:`~timesio.domain.commands.ChatCommandRegistry` (`!` commands) |
| `match_rules` | `WaddleDefinition.rules_key` → :class:`~timesio.domain.match.MatchRules` |
| `mod_tool` | Named handlers over :class:`~timesio.domain.moderation_tools.ModerationToolsService` |

## Non-goals (hard)

- No `importlib` of operator-supplied paths.
- No filesystem plugin discovery / entry-point scanning for untrusted code.
- No runtime un-register / hot-reload of production modules (freeze after bootstrap).
- No GPL Timeline plugin source.

## Deferred next (TI-63 — pipeline #11)

Foundation stays this trusted `ModuleRegistry`. Scheduled on the [deferred pipeline](./deferred-pipeline.md) (not MVP):

1. **Config-defined plugins** — YAML/TOML/env-backed Pydantic list of manifests / enable flags mapping to **in-tree** modules first (declare/enable without hand-wiring every call site).
2. **Hard isolation** — plugin exceptions must not crash the main game; per-call try/supervise and **fail closed** for that extension only.
3. **Later: optional dynamic loader / marketplace** — explicit design before any untrusted path import. Still no Timeline MRO hot-load in core.

## API — `timesio.domain.extensions`

| Type | Role |
|------|------|
| `ExtensionManifest` | Pydantic DTO (`extension_id`, `kind`, `title`, `version`, `source=in_tree`, `entry_key`) |
| `ExtensionModule` | OOP port: `manifest` + `register(registry)` |
| `ModuleRegistry` | Startup host: register modules / commands / match rules / mod tools, then `freeze()` |
| `build_default_module_registry` | Built-ins + optional explicit `modules=` mapping |
| Enums | `ExtensionKind`, `ExtensionSource` |

`WorldEngine.extensions` defaults to `build_default_module_registry(...)` bound to the world chat command registry and mod tools. Match seeding runs **after** the registry wires `MatchService.rules_lookup`.

## How to add a trusted in-tree extension

1. **Write a module** under `src/timesio/extensions/` implementing `ExtensionModule` (see `example_echo.py`).
2. **Register explicitly at startup** — pass it in the `modules=` mapping (dict values are registered; keys are for the caller only):

```python
from timesio.domain.extensions import build_default_module_registry
from timesio.extensions.example_echo import EchoChatCommandModule

registry = build_default_module_registry(
    commands=chat.commands,
    mod_tools=mod_tools,
    modules={"echo": EchoChatCommandModule()},
)
# registry.frozen is True
```

3. **Or** mount a single port without a full module object:

```python
registry = ModuleRegistry(commands=chat.commands)
registry.register_chat_command("echo", echo_handler)
registry.register_match_rules("my_rules", MyMatchRules())
registry.register_mod_tool(ModerationAction.WARN, warn_handler)
registry.freeze()
```

4. **Wire into a world** (optional inject):

```python
engine = WorldEngine(world_id="blizzard", capacity=200, extensions=registry)
```

5. **Ship tests** for the new handler / rules / tool — coverage is part of the done bar.

### Chat commands

Prefer `@ChatCommandRegistry.on(ChatCommandName.…)` for built-ins, or `ModuleRegistry.register_chat_command` / an `ExtensionModule` for additive in-tree commands. The module registry records manifests so operators can list what is loaded (`registry.manifests()`).

### Match rule variants

Built-ins: `MatchRulesKey.STUB` (default waddles), `MatchRulesKey.FIND_FOUR`
(Coffee Shop tables), `MatchRulesKey.MANCALA` (Book Room tables), and
`MatchRulesKey.CARD_JITSU` (Dojo / Sensei / igloo mats) via
`TableDefinition.rules_key` / waddle defs. Unknown keys fall back to
`StubMatchRules`.

```python
@dataclass
class MyRules:
    def initial_state(self, seat_count: int) -> MutableMapping[str, object]: ...
    def apply_input(self, state, *, seat_index, penguin_id, move) -> MatchInputResult: ...
    def forfeit(self, state, *, seat_index, penguin_id) -> MatchInputResult: ...
    def wire_state(self, state) -> tuple[object, ...]: ...

registry.register_match_rules("my_rules", MyRules())
# WaddleDefinition(..., rules_key="my_rules")
# TableDefinition(..., rules_key=MatchRulesKey.FIND_FOUR)
```

### Mod tools

Built-ins register `kick` and `mute` handlers that delegate to `ModerationToolsService`. Additional named tools use `register_mod_tool` + `dispatch_mod_tool`.

## Builtin modules

| Module | `extension_id` |
|--------|----------------|
| `BuiltinChatCommandsModule` | `timesio.chat.commands.builtin` (+ per-command ids) |
| `BuiltinMatchRulesModule` | `timesio.match.rules.stub` |
| `BuiltinFindFourMatchRulesModule` | `timesio.match.rules.find_four` (Coffee Shop tables) |
| `BuiltinMancalaMatchRulesModule` | `timesio.match.rules.mancala` (Book Room tables) |
| `BuiltinCardJitsuMatchRulesModule` | `timesio.match.rules.card_jitsu` (Dojo / Sensei mats) |
| `BuiltinModToolsModule` | `timesio.mod.tools.builtin` (+ kick/mute) |
| `EchoChatCommandModule` | `timesio.chat.command.echo` (**example only**, not default) |

## Tests

- `tests/unit/test_extensions.py`

## References

- System redesign §11 — “MRO plugin `extend()` → Explicit hook registry”
- `docs/handler-routing-design.md` — no auto-discovery; explicit include
- `domain/commands.py` — existing `ChatCommandRegistry`
- `domain/match.py` — `MatchRules` / `get_match_rules`
