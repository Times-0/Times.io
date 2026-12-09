# Plugin / module registry foundation

**Status:** trusted startup registry + config enable/list + crash isolation (TI-65)  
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
- No marketplace / untrusted loader in this track (still deferred — see below).

## Config-defined enable/list (TI-65)

Declare which **in-tree catalog** modules to load without hand-wiring every `WorldEngine` call site.

| Piece | Role |
|-------|------|
| `PluginModuleSpec` / `PluginConfig` | Pydantic DTOs (`key`, `enabled`) |
| `timesio.extensions.catalog` | Allowlisted key → factory (`echo` → `EchoChatCommandModule`) |
| `Settings.plugin_config_path` | Optional TOML path (YAML if PyYAML installed) |
| `Settings.plugin_modules` | CSV of catalog keys (`PLUGIN_MODULES=echo`) |
| `WorldEngine.plugin_config` | Passed into `build_default_module_registry` |

### How-to: enable via config

1. **Add the module** under `src/timesio/extensions/` and register its factory in `extensions/catalog.py` under a stable key.
2. **Enable it** with either:

```bash
# env / dotenv
PLUGIN_MODULES=echo
```

```toml
# configs/plugins.toml  (see configs/plugins.example.toml)
[[modules]]
key = "echo"
enabled = true
```

```bash
PLUGIN_CONFIG_PATH=configs/plugins.toml
```

3. **Or** keep the explicit Python mapping (still supported; wins on key clash with config):

```python
from timesio.domain.extensions import build_default_module_registry
from timesio.domain.plugin_config import parse_plugin_modules_csv
from timesio.extensions.example_echo import EchoChatCommandModule

registry = build_default_module_registry(
    commands=chat.commands,
    mod_tools=mod_tools,
    plugin_config=parse_plugin_modules_csv("echo"),
    # modules={"echo": EchoChatCommandModule()},  # equivalent explicit form
)
```

4. **World gateway** resolves `Settings.resolved_plugin_config()` into `WorldEngine(plugin_config=…)`.

Keys must be catalog ids — never filesystem paths (`../evil` is rejected).

## Crash isolation (TI-65)

`ModuleRegistry(isolate=True)` (default) **fail-closes** per hook so a bad plugin cannot take down the process:

| Hook | On plugin exception |
|------|---------------------|
| `register_module` | Module not kept loaded; id recorded in `failed_module_ids()`; host continues |
| Chat command dispatch | `ChatCommandStatus.ERROR`, no reply; other commands still work |
| Mod tool dispatch | `ModerationToolStatus.DENIED`; no side effect from the failed handler |
| Match rules (`IsolatedMatchRules`) | `accepted=False` / safe stub state; world loop continues |

Registry programming errors (`ExtensionError`: frozen, duplicate id, non-in-tree source) still raise. Set `isolate=False` only in tests that assert propagation.

## Deferred later (pipeline #11 remainder)

1. ~~Config-defined in-tree enable/list~~ — **done** (this document / TI-65).
2. ~~Hard isolation~~ — **done** (this document / TI-65).
3. **Optional dynamic loader / marketplace** — explicit design before any untrusted path import. Still no Timeline MRO hot-load in core.

## API — `timesio.domain.extensions`

| Type | Role |
|------|------|
| `ExtensionManifest` | Pydantic DTO (`extension_id`, `kind`, `title`, `version`, `source=in_tree`, `entry_key`) |
| `ExtensionModule` | OOP port: `manifest` + `register(registry)` |
| `ModuleRegistry` | Startup host: register modules / commands / match rules / mod tools, then `freeze()` |
| `IsolatedMatchRules` | Fail-closed proxy around `MatchRules` |
| `build_default_module_registry` | Built-ins + `plugin_config=` + optional `modules=` |
| Enums | `ExtensionKind`, `ExtensionSource` |

Related: `timesio.domain.plugin_config`, `timesio.extensions.catalog`.

`WorldEngine.extensions` defaults to `build_default_module_registry(...)` bound to the world chat command registry and mod tools. Match seeding runs **after** the registry wires `MatchService.rules_lookup`.

## How to add a trusted in-tree extension

1. **Write a module** under `src/timesio/extensions/` implementing `ExtensionModule` (see `example_echo.py`).
2. **Add a catalog key** in `extensions/catalog.py` (required for config/env enable).
3. **Enable via config** (`PLUGIN_MODULES` / TOML) **or** pass `modules=` at startup:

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

4. **Or** mount a single port without a full module object:

```python
registry = ModuleRegistry(commands=chat.commands)
registry.register_chat_command("echo", echo_handler)
registry.register_match_rules("my_rules", MyMatchRules())
registry.register_mod_tool(ModerationAction.WARN, warn_handler)
registry.freeze()
```

5. **Wire into a world** (optional inject):

```python
engine = WorldEngine(world_id="blizzard", capacity=200, extensions=registry)
# or: WorldEngine(..., plugin_config=parse_plugin_modules_csv("echo"))
```

6. **Ship tests** for the new handler / rules / tool — coverage is part of the done bar.

### Chat commands

Prefer `@ChatCommandRegistry.on(ChatCommandName.…)` for built-ins, or `ModuleRegistry.register_chat_command` / an `ExtensionModule` for additive in-tree commands. The module registry records manifests so operators can list what is loaded (`registry.manifests()`).

### Match rule variants

Built-ins: `MatchRulesKey.STUB` (default waddles), `MatchRulesKey.FIND_FOUR`
(Coffee Shop tables), `MatchRulesKey.MANCALA` (Book Room tables),
`MatchRulesKey.CARD_JITSU` (Dojo / Sensei / igloo mats),
`MatchRulesKey.SLED` (Ski Hill tracks), and `MatchRulesKey.TREASURE_HUNT`
(Cove tables) via `TableDefinition.rules_key` / waddle defs. Unknown keys fall
back to `StubMatchRules`. Registered rules are wrapped in `IsolatedMatchRules`
when isolation is on.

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

| Module | `extension_id` | Catalog key |
|--------|----------------|-------------|
| `BuiltinChatCommandsModule` | `timesio.chat.commands.builtin` (+ per-command ids) | (always on) |
| `BuiltinMatchRulesModule` | `timesio.match.rules.stub` | (always on) |
| `BuiltinFindFourMatchRulesModule` | `timesio.match.rules.find_four` (Coffee Shop tables) | (always on) |
| `BuiltinMancalaMatchRulesModule` | `timesio.match.rules.mancala` (Book Room tables) | (always on) |
| `BuiltinCardJitsuMatchRulesModule` | `timesio.match.rules.card_jitsu` (Dojo / Sensei mats) | (always on) |
| `BuiltinSledMatchRulesModule` | `timesio.match.rules.sled` (Ski Hill tracks) | (always on) |
| `BuiltinTreasureHuntMatchRulesModule` | `timesio.match.rules.treasure_hunt` (Cove tables) | (always on) |
| `BuiltinModToolsModule` | `timesio.mod.tools.builtin` (+ kick/mute) | (always on) |
| `EchoChatCommandModule` | `timesio.chat.command.echo` | `echo` (opt-in) |

## Tests

- `tests/unit/test_extensions.py`
- `tests/unit/test_plugin_config_isolation.py`

## References

- System redesign §11 — “MRO plugin `extend()` → Explicit hook registry”
- `docs/handler-routing-design.md` — no auto-discovery; explicit include
- `docs/deferred-pipeline.md` — pipeline #11 (marketplace remainder)
- `domain/commands.py` — existing `ChatCommandRegistry`
- `domain/match.py` — `MatchRules` / `get_match_rules`
- `configs/plugins.example.toml` — sample enable/list
